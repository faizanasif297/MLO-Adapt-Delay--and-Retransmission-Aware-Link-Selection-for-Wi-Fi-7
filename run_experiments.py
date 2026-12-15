import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mlo_simulator import (run_simulation, RoundRobinScheduler, StaticSplitScheduler,
                           EarliestAvailableScheduler, MloAdaptScheduler, PACKET_BITS)
from new_schedulers import OwnQueueScheduler, MloAdaptV2Scheduler

FOREGROUND_RATE = 1500
SEEDS = range(1, 11)
CLEAN = (300, 0.02)
INTERFERED = (2500, 0.15)

SCENARIOS = {
    "Symmetric load": (10, [[(0, 10, *CLEAN)], [(0, 10, *CLEAN)]]),
    "Unequal interference": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]]),
    "Dynamic load changes": (20, [
        [(0, 12, *CLEAN), (12, 17, *INTERFERED), (17, 20, *CLEAN)],
        [(0, 5, *CLEAN), (5, 10, *INTERFERED), (10, 20, *CLEAN)]]),
}

SCHEDULERS = [RoundRobinScheduler, StaticSplitScheduler, EarliestAvailableScheduler, MloAdaptScheduler,
              OwnQueueScheduler, MloAdaptV2Scheduler]

def summarize(runs):
    all_delays = np.concatenate([run["delays_ms"] for run in runs])
    per_run_p95 = [np.percentile(run["delays_ms"], 95) for run in runs]
    return {
        "mean_delay_ms": np.mean([np.mean(run["delays_ms"]) for run in runs]),
        "p95_delay_ms": np.mean(per_run_p95),
        "p99_delay_ms": np.mean([np.percentile(run["delays_ms"], 99) for run in runs]),
        "delivery_ratio": np.mean([run["delivered"] / run["sent"] for run in runs]),
        "throughput_mbps": np.mean([run["delivered"] * PACKET_BITS / run["duration"] / 1e6 for run in runs]),
        "switches_per_second": np.mean([run["switches"] / run["duration"] for run in runs]),
        "pooled_delays": all_delays,
    }


results = {}
for scenario_name, (duration, scenario) in SCENARIOS.items():
    for scheduler_class in SCHEDULERS:
        runs = [run_simulation(scenario, scheduler_class, seed, duration, FOREGROUND_RATE) for seed in SEEDS]
        results[(scenario_name, scheduler_class.name)] = summarize(runs)

with open("results.csv", "w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["scenario", "policy", "mean_ms", "p95_ms", "p99_ms", "delivery_ratio", "throughput_mbps", "switches_per_s"])
    for (scenario_name, policy_name), value in results.items():
        writer.writerow([scenario_name, policy_name, round(value["mean_delay_ms"], 3), round(value["p95_delay_ms"], 3),
                         round(value["p99_delay_ms"], 3), round(value["delivery_ratio"], 4),
                         round(value["throughput_mbps"], 2), round(value["switches_per_second"], 2)])
        print(scenario_name, "|", policy_name, "|", *(f"{value[k]:.3f}" for k in
              ["mean_delay_ms", "p95_delay_ms", "p99_delay_ms", "delivery_ratio", "throughput_mbps", "switches_per_second"]))

figure, (cdf_axis, bar_axis) = plt.subplots(1, 2, figsize=(11, 4))
for scheduler_class in SCHEDULERS:
    delays = np.sort(results[("Unequal interference", scheduler_class.name)]["pooled_delays"])
    cdf_axis.plot(delays, np.arange(1, len(delays) + 1) / len(delays), label=scheduler_class.name)
cdf_axis.set_xscale("log")
cdf_axis.set_xlabel("End-to-end delay (ms)")
cdf_axis.set_ylabel("CDF")
cdf_axis.set_title("(a) Delay CDF, unequal interference")
cdf_axis.legend(fontsize=7)
cdf_axis.grid(alpha=0.3)

bar_width = 0.13
for offset, scheduler_class in enumerate(SCHEDULERS):
    values = [results[(name, scheduler_class.name)]["p95_delay_ms"] for name in SCENARIOS]
    bar_axis.bar(np.arange(len(SCENARIOS)) + offset * bar_width, values, bar_width, label=scheduler_class.name)
bar_axis.set_xticks(np.arange(len(SCENARIOS)) + 2.5 * bar_width)
bar_axis.set_xticklabels(SCENARIOS.keys(), fontsize=8)
bar_axis.set_yscale("log")
bar_axis.set_ylabel("95th percentile delay (ms)")
bar_axis.set_title("(b) 95th percentile delay per scenario")
bar_axis.grid(alpha=0.3, axis="y")
figure.tight_layout()
figure.savefig("results_figure.png", dpi=200)