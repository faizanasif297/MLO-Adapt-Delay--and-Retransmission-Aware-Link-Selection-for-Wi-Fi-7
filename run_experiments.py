"""Run all scenarios and policies, write results.csv and results_figure.png.

Seeds 1-10 were used while tuning the schedulers, so the reported results use
the fresh seeds 11-30. Every policy sees exactly the same arrival traffic for a
given seed, which makes the comparison fair.
"""

import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mlo_simulator import (run_simulation, RoundRobinScheduler, StaticSplitScheduler,
                           EarliestAvailableScheduler, MloAdaptScheduler, PACKET_BITS)
from new_schedulers import OwnQueueScheduler, MloAdaptV2Scheduler, MloAdaptV3Scheduler

FOREGROUND_RATE = 1500  # packets per second for the delay-sensitive flow
SEEDS = range(11, 31)  # tuned on seeds 1-10, reported on 11-30
# A condition segment is (start, end, background_rate, loss_probability).
CLEAN = (300, 0.02)       # light background traffic, 2% loss
INTERFERED = (2500, 0.15)  # heavy background traffic, 15% loss
LOSSY = (2000, 0.40)       # heavy background traffic, 40% loss

# Each scenario is (duration in seconds, list of condition segments per link).
SCENARIOS = {
    "Symmetric load": (10, [[(0, 10, *CLEAN)], [(0, 10, *CLEAN)]]),
    "Unequal interference": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]]),
    "Dynamic load changes": (20, [
        [(0, 12, *CLEAN), (12, 17, *INTERFERED), (17, 20, *CLEAN)],
        [(0, 5, *CLEAN), (5, 10, *INTERFERED), (10, 20, *CLEAN)]]),
    "High load": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]]),
    "High loss": (10, [[(0, 10, *CLEAN)], [(0, 10, *LOSSY)]]),
}
RATES = {"High load": 4000}  # packets per second; other scenarios use FOREGROUND_RATE
SCHEDULERS = [RoundRobinScheduler, StaticSplitScheduler, EarliestAvailableScheduler, MloAdaptScheduler,
              OwnQueueScheduler, MloAdaptV2Scheduler, MloAdaptV3Scheduler]


def summarize(runs):
    """Average the per-seed metrics and keep pooled delays for the CDF plot."""
    return {
        "mean_delay_ms": np.mean([np.mean(run["delays_ms"]) for run in runs]),
        "p95_delay_ms": np.mean([np.percentile(run["delays_ms"], 95) for run in runs]),
        "p99_delay_ms": np.mean([np.percentile(run["delays_ms"], 99) for run in runs]),
        # Mean absolute difference between consecutive packet delays.
        "jitter_ms": np.mean([np.mean(np.abs(np.diff(run["delays_ms"]))) for run in runs]),
        # Total retries divided by total packets sent.
        "retries_per_packet": np.mean([run["retries"] / run["sent"] for run in runs]),
        "delivery_ratio": np.mean([run["delivered"] / run["sent"] for run in runs]),
        "throughput_mbps": np.mean([run["delivered"] * PACKET_BITS / run["duration"] / 1e6 for run in runs]),
        "switches_per_second": np.mean([run["switches"] / run["duration"] for run in runs]),
        "pooled_delays": np.concatenate([run["delays_ms"] for run in runs]),
    }


results = {}
for scenario_name, (duration, scenario) in SCENARIOS.items():
    rate = RATES.get(scenario_name, FOREGROUND_RATE)
    for scheduler_class in SCHEDULERS:
        runs = [run_simulation(scenario, scheduler_class, seed, duration, rate) for seed in SEEDS]
        results[(scenario_name, scheduler_class.name)] = summarize(runs)

COLUMNS = ["mean_delay_ms", "p95_delay_ms", "p99_delay_ms", "jitter_ms", "retries_per_packet",
           "delivery_ratio", "throughput_mbps", "switches_per_second"]
with open("results.csv", "w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["scenario", "policy", "mean_ms", "p95_ms", "p99_ms", "jitter_ms",
                     "retries_per_packet", "delivery_ratio", "throughput_mbps", "switches_per_s"])
    for (scenario_name, policy_name), value in results.items():
        writer.writerow([scenario_name, policy_name] + [round(value[c], 4) for c in COLUMNS])
        print(scenario_name, "|", policy_name, "|", *(f"{value[c]:.3f}" for c in COLUMNS))

# Left panel: delay CDF for unequal interference. Right panel: p95 per scenario.
figure, (cdf_axis, bar_axis) = plt.subplots(1, 2, figsize=(13, 4.5))
for scheduler_class in SCHEDULERS:
    delays = np.sort(results[("Unequal interference", scheduler_class.name)]["pooled_delays"])
    cdf_axis.plot(delays, np.arange(1, len(delays) + 1) / len(delays), label=scheduler_class.name)
cdf_axis.set_xscale("log")
cdf_axis.set_xlabel("End-to-end delay (ms)")
cdf_axis.set_ylabel("CDF")
cdf_axis.set_title("(a) Delay CDF, unequal interference")
cdf_axis.legend(fontsize=7)
cdf_axis.grid(alpha=0.3)

bar_width = 0.12
for offset, scheduler_class in enumerate(SCHEDULERS):
    values = [results[(name, scheduler_class.name)]["p95_delay_ms"] for name in SCENARIOS]
    bar_axis.bar(np.arange(len(SCENARIOS)) + offset * bar_width, values, bar_width, label=scheduler_class.name)
bar_axis.set_xticks(np.arange(len(SCENARIOS)) + (len(SCHEDULERS) - 1) / 2 * bar_width)
bar_axis.set_xticklabels([name.replace(" ", "\n", 1) for name in SCENARIOS], fontsize=8)
bar_axis.set_yscale("log")
bar_axis.set_ylabel("95th percentile delay (ms)")
bar_axis.set_title("(b) 95th percentile delay per scenario")
bar_axis.grid(alpha=0.3, axis="y")
figure.tight_layout()
figure.savefig("results_figure.png", dpi=200)
