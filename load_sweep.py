"""Sweep offered foreground load and plot throughput and tail delay vs load.

For each traffic rate this runs the main policies on 10 seeds and records
throughput, p95/p99 delay and delivery ratio. The output is load_sweep.csv and
load_sweep.png (throughput vs offered load and p95 vs offered load).
"""

import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from mlo_simulator import (run_simulation, EarliestAvailableScheduler, MloAdaptScheduler,
                           PACKET_BITS)
from new_schedulers import OwnQueueScheduler, MloAdaptV2Scheduler, MloAdaptV3Scheduler

SEEDS = range(11, 21)  # 10 seeds; same reporting range as the main experiments
CLEAN = (300, 0.02)
INTERFERED = (2500, 0.15)
RATES = [500, 1000, 1500, 2000, 3000, 4000, 5000]  # foreground packets per second
SCENARIOS = {
    "Symmetric load": (10, [[(0, 10, *CLEAN)], [(0, 10, *CLEAN)]]),
    "Unequal interference": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]]),
}
SCHEDULERS = [EarliestAvailableScheduler, OwnQueueScheduler, MloAdaptScheduler,
              MloAdaptV2Scheduler, MloAdaptV3Scheduler]


def run_point(scenario, duration, scheduler_class, rate, seeds):
    """Average throughput, p95/p99 delay and delivery ratio over the seeds."""
    runs = [run_simulation(scenario, scheduler_class, seed, duration, rate) for seed in seeds]
    return {
        "throughput_mbps": np.mean([run["delivered"] * PACKET_BITS / run["duration"] / 1e6 for run in runs]),
        "p95_ms": np.mean([np.percentile(run["delays_ms"], 95) for run in runs]),
        "p99_ms": np.mean([np.percentile(run["delays_ms"], 99) for run in runs]),
        "delivery_ratio": np.mean([run["delivered"] / run["sent"] for run in runs]),
    }


rows = []
for scenario_name, (duration, scenario) in SCENARIOS.items():
    for scheduler_class in SCHEDULERS:
        for rate in RATES:
            stats = run_point(scenario, duration, scheduler_class, rate, SEEDS)
            offered_mbps = rate * PACKET_BITS / 1e6
            row = {
                "scenario": scenario_name,
                "policy": scheduler_class.name,
                "rate_packets_per_s": rate,
                "offered_load_mbps": round(offered_mbps, 3),
                "throughput_mbps": round(float(stats["throughput_mbps"]), 3),
                "p95_ms": round(float(stats["p95_ms"]), 3),
                "p99_ms": round(float(stats["p99_ms"]), 3),
                "delivery_ratio": round(float(stats["delivery_ratio"]), 4),
            }
            rows.append(row)
            print(f"{scenario_name:20s} | {scheduler_class.name:26s} | {rate:5d} pkt/s | "
                  f"throughput {row['throughput_mbps']:6.2f} Mbps | p95 {row['p95_ms']:8.3f} ms")

with open("load_sweep.csv", "w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

figure, axes = plt.subplots(2, 2, figsize=(12, 8))
for row_index, scenario_name in enumerate(SCENARIOS):
    throughput_axis = axes[row_index][0]
    delay_axis = axes[row_index][1]
    for scheduler_class in SCHEDULERS:
        policy_rows = [row for row in rows
                       if row["scenario"] == scenario_name and row["policy"] == scheduler_class.name]
        offered = [row["offered_load_mbps"] for row in policy_rows]
        throughput = [row["throughput_mbps"] for row in policy_rows]
        p95 = [row["p95_ms"] for row in policy_rows]
        throughput_axis.plot(offered, throughput, marker="o", label=scheduler_class.name)
        delay_axis.plot(offered, p95, marker="o", label=scheduler_class.name)
    throughput_axis.plot([0, max(offered)], [0, max(offered)], "k--", linewidth=1, label="Ideal (offered load)")
    throughput_axis.set_xlabel("Offered load (Mbps)")
    throughput_axis.set_ylabel("Throughput (Mbps)")
    throughput_axis.set_title(f"(a) {scenario_name}: throughput")
    throughput_axis.grid(alpha=0.3)
    delay_axis.set_xlabel("Offered load (Mbps)")
    delay_axis.set_ylabel("95th percentile delay (ms)")
    delay_axis.set_yscale("log")
    delay_axis.set_title(f"(b) {scenario_name}: p95 delay")
    delay_axis.grid(alpha=0.3, which="both")
axes[0][0].legend(fontsize=7)
figure.tight_layout()
figure.savefig("load_sweep.png", dpi=200)
