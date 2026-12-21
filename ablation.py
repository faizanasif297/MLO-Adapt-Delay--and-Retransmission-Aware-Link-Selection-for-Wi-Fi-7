"""Switches off one part of MLO-Adapt v2 at a time to show what each part contributes.

The variants use the same seeds (11-30) and the same two scenarios as the main
experiments. MloAdaptV3Scheduler is included as a reference because it is
equivalent to v2 without probing.
"""

from functools import partial

import numpy as np

from mlo_simulator import run_simulation
from new_schedulers import MloAdaptV2Scheduler, MloAdaptV3Scheduler

SEEDS = range(11, 31)
CLEAN = (300, 0.02)
INTERFERED = (2500, 0.15)
SCENARIOS = {
    "Unequal interference": (10, [[(0, 10, *CLEAN)], [(0, 10, *INTERFERED)]]),
    "Dynamic load changes": (20, [
        [(0, 12, *CLEAN), (12, 17, *INTERFERED), (17, 20, *CLEAN)],
        [(0, 5, *CLEAN), (5, 10, *INTERFERED), (10, 20, *CLEAN)]]),
}
# partial() fixes a constructor argument so the same scheduler class can be
# tested with one feature disabled.
VARIANTS = {
    "v3 (reference)": MloAdaptV3Scheduler,
    "Full v2": MloAdaptV2Scheduler,
    "No retry term": partial(MloAdaptV2Scheduler, retry_weight=0.0),
    "No probing": partial(MloAdaptV2Scheduler, probe_interval=1e9),
    "No tie splitting": partial(MloAdaptV2Scheduler, tie_margin=0.0),
}

for scenario_name, (duration, scenario) in SCENARIOS.items():
    print(scenario_name)
    for variant_name, scheduler in VARIANTS.items():
        runs = [run_simulation(scenario, scheduler, seed, duration, 1500) for seed in SEEDS]
        p95 = np.mean([np.percentile(run["delays_ms"], 95) for run in runs])
        p99 = np.mean([np.percentile(run["delays_ms"], 99) for run in runs])
        print(f"  {variant_name:18s} p95={p95:.3f} ms  p99={p99:.3f} ms")
