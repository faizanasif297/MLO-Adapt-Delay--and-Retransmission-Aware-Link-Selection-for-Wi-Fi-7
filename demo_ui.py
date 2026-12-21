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
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOST = "127.0.0.1"
PORT = int(os.environ.get("MLO_DEMO_PORT", "8000"))

STATIC_FILES = {
    "/results_figure.png": ("results_figure.png", "image/png"),
    "/load_sweep.png": ("load_sweep.png", "image/png"),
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
        elif path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            self.send_file(filename, content_type)
        else:
            self.send_json({"error": "not found"}, status=404)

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
