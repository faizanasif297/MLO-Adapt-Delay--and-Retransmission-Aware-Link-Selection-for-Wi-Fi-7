"""Compare MLO-Adapt v3 with the realistic shortest-own-queue baseline.

Reads results.csv and writes results_summary.csv with the percentage change
for mean, p95 and p99 delay. A negative change means v3 has lower delay.
"""

import csv

BASELINE = "Shortest own queue"
PROPOSED = "MLO-Adapt v3"

with open("results.csv") as file:
    rows = list(csv.DictReader(file))

by_key = {(row["scenario"], row["policy"]): row for row in rows}
scenario_names = list(dict.fromkeys(row["scenario"] for row in rows))

summary = []
for scenario_name in scenario_names:
    baseline = by_key[(scenario_name, BASELINE)]
    proposed = by_key[(scenario_name, PROPOSED)]
    entry = {"scenario": scenario_name}
    for column in ["mean_ms", "p95_ms", "p99_ms"]:
        before, after = float(baseline[column]), float(proposed[column])
        entry[column + "_baseline"] = before
        entry[column + "_v3"] = after
        entry[column + "_change_percent"] = round((after - before) / before * 100, 1)
    summary.append(entry)

with open("results_summary.csv", "w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=list(summary[0].keys()))
    writer.writeheader()
    writer.writerows(summary)

print(f"MLO-Adapt v3 compared with {BASELINE} (negative change = lower delay)")
for entry in summary:
    print(f"{entry['scenario']:22s} p95 {entry['p95_ms_baseline']:8.3f} -> {entry['p95_ms_v3']:6.3f} ms "
          f"({entry['p95_ms_change_percent']:+.1f}%)   p99 {entry['p99_ms_baseline']:8.3f} -> {entry['p99_ms_v3']:6.3f} ms "
          f"({entry['p99_ms_change_percent']:+.1f}%)")
