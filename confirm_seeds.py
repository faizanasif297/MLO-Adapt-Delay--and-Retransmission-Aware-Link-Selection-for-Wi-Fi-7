"""Compare v3 with v2 and the baselines on seeds 31-50.

These seeds were never used for tuning or for the reported results, so this
script is a confirmation check that the main conclusions still hold.
"""

import numpy as np

from mlo_simulator import run_simulation, EarliestAvailableScheduler
from new_schedulers import OwnQueueScheduler, MloAdaptV2Scheduler, MloAdaptV3Scheduler

SEEDS = range(31, 51)
CLEAN = (300, 0.02)
INTERFERED = (2500, 0.15)
LOSSY = (2000, 0.40)
SCENARIOS = {
    "Unequal interference": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]], 1500),
    "Dynamic load changes": (20, [
        [(0, 12, *CLEAN), (12, 17, *INTERFERED), (17, 20, *CLEAN)],
        [(0, 5, *CLEAN), (5, 10, *INTERFERED), (10, 20, *CLEAN)]], 1500),
    "High load": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]], 4000),
    "High loss": (10, [[(0, 10, *CLEAN)], [(0, 10, *LOSSY)]], 1500),
}
SCHEDULERS = [EarliestAvailableScheduler, OwnQueueScheduler, MloAdaptV2Scheduler, MloAdaptV3Scheduler]

for scenario_name, (duration, scenario, rate) in SCENARIOS.items():
    print(scenario_name)
    for scheduler in SCHEDULERS:
        runs = [run_simulation(scenario, scheduler, seed, duration, rate) for seed in SEEDS]
        p95 = np.mean([np.percentile(run["delays_ms"], 95) for run in runs])
        p99 = np.mean([np.percentile(run["delays_ms"], 99) for run in runs])
        print(f"  {scheduler.name:28s} p95={p95:8.3f} ms  p99={p99:8.3f} ms")
