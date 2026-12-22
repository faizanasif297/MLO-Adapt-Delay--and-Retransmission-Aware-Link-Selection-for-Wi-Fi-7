"""Local demo dashboard for the MLO-Adapt project.

Run: python demo_ui.py
Then open http://127.0.0.1:8000 in a browser (opened automatically).

Only the Python standard library is used for the server. The page reads the
existing results.csv / results_summary.csv / load_sweep.csv files and can run
a small live simulation using the project modules.
"""

import csv
import json
import os
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from mlo_simulator import (run_simulation, RoundRobinScheduler, StaticSplitScheduler,
                           EarliestAvailableScheduler, MloAdaptScheduler, PACKET_BITS)
from new_schedulers import OwnQueueScheduler, MloAdaptV2Scheduler, MloAdaptV3Scheduler

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOST = "127.0.0.1"
PORT = int(os.environ.get("MLO_DEMO_PORT", "8000"))

STATIC_FILES = {
    "/results_figure.png": ("results_figure.png", "image/png"),
    "/load_sweep.png": ("load_sweep.png", "image/png"),
}

# Same scenarios as run_experiments.py, used by the live demo endpoint.
CLEAN = (300, 0.02)
INTERFERED = (2500, 0.15)
LOSSY = (2000, 0.40)
LIVE_SCENARIOS = {
    "Symmetric load": (10, [[(0, 10, *CLEAN)], [(0, 10, *CLEAN)]], 1500),
    "Unequal interference": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]], 1500),
    "Dynamic load changes": (20, [
        [(0, 12, *CLEAN), (12, 17, *INTERFERED), (17, 20, *CLEAN)],
        [(0, 5, *CLEAN), (5, 10, *INTERFERED), (10, 20, *CLEAN)]], 1500),
    "High load": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]], 4000),
    "High loss": (10, [[(0, 10, *CLEAN)], [(0, 10, *LOSSY)]], 1500),
}
LIVE_SCHEDULERS = [RoundRobinScheduler, StaticSplitScheduler, EarliestAvailableScheduler,
                   OwnQueueScheduler, MloAdaptScheduler, MloAdaptV2Scheduler, MloAdaptV3Scheduler]

# The two scenarios used by load_sweep.py, reused by the live load-point endpoint.
SWEEP_SCENARIOS = {
    "Symmetric load": (10, [[(0, 10, *CLEAN)], [(0, 10, *CLEAN)]]),
    "Unequal interference": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]]),
}
LOAD_POINT_SCHEDULERS = [EarliestAvailableScheduler, OwnQueueScheduler, MloAdaptV3Scheduler]


def percentile(values, q):
    """Percentile with linear interpolation (same as numpy.percentile default)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * q / 100.0
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    fraction = position - low
    return ordered[low] + (ordered[high] - ordered[low]) * fraction


def run_live_demo(scenario_name, seed_count):
    """Run all policies on a small fresh seed set and return summary rows."""
    if scenario_name not in LIVE_SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario_name}")
    seed_count = max(1, min(int(seed_count), 10))
    duration, scenario, rate = LIVE_SCENARIOS[scenario_name]
    seeds = list(range(11, 11 + seed_count))
    started = time.perf_counter()
    rows = []
    for scheduler_class in LIVE_SCHEDULERS:
        runs = [run_simulation(scenario, scheduler_class, seed, duration, rate) for seed in seeds]
        rows.append({
            "policy": scheduler_class.name,
            "mean_ms": round(sum(sum(r["delays_ms"]) / len(r["delays_ms"]) for r in runs) / len(runs), 4),
            "p95_ms": round(sum(percentile(r["delays_ms"], 95) for r in runs) / len(runs), 4),
            "p99_ms": round(sum(percentile(r["delays_ms"], 99) for r in runs) / len(runs), 4),
            "retries_per_packet": round(sum(r["retries"] / r["sent"] for r in runs) / len(runs), 4),
            "throughput_mbps": round(sum(r["delivered"] * PACKET_BITS / r["duration"] / 1e6 for r in runs) / len(runs), 3),
            "switches_per_s": round(sum(r["switches"] / r["duration"] for r in runs) / len(runs), 2),
        })
    elapsed = round(time.perf_counter() - started, 2)
    by_policy = {row["policy"]: row for row in rows}
    baseline = by_policy["Shortest own queue"]
    proposed = by_policy["MLO-Adapt v3"]
    oracle = by_policy["Oracle earliest-available"]
    comparison = {
        "baseline": baseline["policy"],
        "p95_change_percent": round((proposed["p95_ms"] - baseline["p95_ms"]) / baseline["p95_ms"] * 100, 1),
        "p99_change_percent": round((proposed["p99_ms"] - baseline["p99_ms"]) / baseline["p99_ms"] * 100, 1),
        "mean_change_percent": round((proposed["mean_ms"] - baseline["mean_ms"]) / baseline["mean_ms"] * 100, 1),
        "oracle_p95_ms": oracle["p95_ms"],
        "oracle_p99_ms": oracle["p99_ms"],
    }
    return {
        "scenario": scenario_name,
        "seeds": seeds,
        "duration": duration,
        "rate_packets_per_s": rate,
        "elapsed_seconds": elapsed,
        "rows": rows,
        "comparison": comparison,
    }


def run_load_point(scenario_name, rate, seed_count):
    """Run one load-sweep point live, so the page can show fresh numbers."""
    if scenario_name not in SWEEP_SCENARIOS:
        raise ValueError(f"Unknown sweep scenario: {scenario_name}")
    rate = int(rate)
    if not 100 <= rate <= 6000:
        raise ValueError("Rate must be between 100 and 6000 packets per second")
    seed_count = max(1, min(int(seed_count), 3))
    duration, scenario = SWEEP_SCENARIOS[scenario_name]
    seeds = list(range(11, 11 + seed_count))
    started = time.perf_counter()
    rows = []
    for scheduler_class in LOAD_POINT_SCHEDULERS:
        runs = [run_simulation(scenario, scheduler_class, seed, duration, rate) for seed in seeds]
        rows.append({
            "policy": scheduler_class.name,
            "rate_packets_per_s": rate,
            "offered_load_mbps": round(rate * PACKET_BITS / 1e6, 3),
            "throughput_mbps": round(sum(r["delivered"] * PACKET_BITS / r["duration"] / 1e6 for r in runs) / len(runs), 3),
            "p95_ms": round(sum(percentile(r["delays_ms"], 95) for r in runs) / len(runs), 3),
            "p99_ms": round(sum(percentile(r["delays_ms"], 99) for r in runs) / len(runs), 3),
            "delivery_ratio": round(sum(r["delivered"] / r["sent"] for r in runs) / len(runs), 4),
        })
    elapsed = round(time.perf_counter() - started, 2)
    by_policy = {row["policy"]: row for row in rows}
    baseline = by_policy["Shortest own queue"]
    proposed = by_policy["MLO-Adapt v3"]
    oracle = by_policy["Oracle earliest-available"]
    comparison = {
        "p95_change_percent": round((proposed["p95_ms"] - baseline["p95_ms"]) / baseline["p95_ms"] * 100, 1),
        "p99_change_percent": round((proposed["p99_ms"] - baseline["p99_ms"]) / baseline["p99_ms"] * 100, 1),
        "oracle_p95_ms": oracle["p95_ms"],
        "oracle_p99_ms": oracle["p99_ms"],
    }
    return {
        "scenario": scenario_name,
        "seeds": seeds,
        "rate_packets_per_s": rate,
        "offered_load_mbps": round(rate * PACKET_BITS / 1e6, 3),
        "duration": duration,
        "elapsed_seconds": elapsed,
        "rows": rows,
        "comparison": comparison,
    }


def read_csv_rows(filename):
    """Read a CSV file from the project folder as a list of dictionaries."""
    path = os.path.join(BASE_DIR, filename)
    if not os.path.isfile(path):
        return None
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        for key, value in list(row.items()):
            try:
                row[key] = float(value) if ("." in value or "e" in value.lower()) else int(value)
            except (TypeError, ValueError):
                pass
    return rows


class DemoHandler(BaseHTTPRequestHandler):
    """Serve the dashboard page, CSV data as JSON and the result images."""

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, filename, content_type):
        path = os.path.join(BASE_DIR, filename)
        if not os.path.isfile(path):
            self.send_json({"error": f"{filename} not found"}, status=404)
            return
        with open(path, "rb") as file:
            body = file.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html", "/demo_ui.html"):
            self.send_file("demo_ui.html", "text/html; charset=utf-8")
        elif path == "/api/health":
            self.send_json({
                "status": "ok",
                "results": os.path.isfile(os.path.join(BASE_DIR, "results.csv")),
                "summary": os.path.isfile(os.path.join(BASE_DIR, "results_summary.csv")),
                "load_sweep": os.path.isfile(os.path.join(BASE_DIR, "load_sweep.csv")),
            })
        elif path == "/api/results":
            rows = read_csv_rows("results.csv")
            if rows is None:
                self.send_json({"error": "results.csv not found. Run python run_experiments.py first."}, status=404)
            else:
                self.send_json({"rows": rows})
        elif path == "/api/summary":
            rows = read_csv_rows("results_summary.csv")
            if rows is None:
                self.send_json({"error": "results_summary.csv not found. Run python make_tables.py first."}, status=404)
            else:
                self.send_json({"rows": rows})
        elif path == "/api/load-sweep":
            rows = read_csv_rows("load_sweep.csv")
            if rows is None:
                self.send_json({"error": "load_sweep.csv not found. Run python load_sweep.py first."}, status=404)
            else:
                self.send_json({"rows": rows})
        elif path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            self.send_file(filename, content_type)
        else:
            self.send_json({"error": "not found"}, status=404)

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/run", "/api/load-point"):
            self.send_json({"error": "not found"}, status=404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length else b"{}"
            payload = json.loads(body.decode("utf-8"))
            if path == "/api/run":
                result = run_live_demo(payload.get("scenario", "Unequal interference"),
                                       payload.get("seeds", 3))
            else:
                result = run_load_point(payload.get("scenario", "Unequal interference"),
                                        payload.get("rate", 4000),
                                        payload.get("seeds", 1))
            self.send_json(result)
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            self.send_json({"error": str(error)}, status=400)
        except Exception as error:
            self.send_json({"error": f"Simulation failed: {error}"}, status=500)

    def log_message(self, format, *args):
        # Keep the terminal quiet except for real errors.
        pass


def main():
    server = ThreadingHTTPServer((HOST, PORT), DemoHandler)
    url = f"http://{HOST}:{PORT}"
    print(f"MLO-Adapt demo dashboard running at {url}")
    print("Press Ctrl+C to stop.")
    if os.environ.get("MLO_NO_BROWSER") != "1":
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
