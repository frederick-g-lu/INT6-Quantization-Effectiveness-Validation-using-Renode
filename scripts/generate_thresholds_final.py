#!/usr/bin/env python3
"""Generate Phase 3 bound tables without claiming FPGA speedup."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKLOADS = {"stem": (27, 7), "depthwise": (9, 3), "pointwise_small": (32, 8), "pointwise_medium": (512, 128), "pointwise_large": (1024, 256), "fc": (1024, 256)}
CLOCKS = (16_000_000, 40_000_000, 80_000_000)
C_BOUNDS = (10, 12, 16, 22)

instr = json.loads((ROOT / "results/instr_counts.json").read_text())
cost = yaml.safe_load((ROOT / "config/cost_model.yaml").read_text())
t_min = cost["bridge"]["minimum_access_time_seconds"]["value"]

def selected(name: str) -> dict:
    return instr["arms"][name]["selected_hot_paths"]["main"]

def bounds(path: dict) -> dict:
    classes = path["instruction_classes"]
    low = sum(classes.values())
    high = sum(count * ({"load": 2, "store": 2, "branch": 3, "multiply_accumulate": 1}.get(name, 2)) for name, count in classes.items())
    return {"C_LOW": low, "C_HIGH": high, "label": "Assumption-based bound; counts are Analytical instruction counts, not cycles"}

cpu_bounds = {name: bounds(selected(name)) for name in ("S0", "S1", "S1b")}
cpu_bounds["S4"] = cpu_bounds["S0"]
report = {
    "label": "Analytical",
    "status": "PASS_WITH_UNRESOLVED_INPUTS",
    "inputs": {
        "t_min_seconds": {"value": t_min, "label": "SOURCED_UNVERIFIED", "interpretation": cost["bridge"]["minimum_access_time_seconds"]["interpretation"]},
        "firmware_c40_hz": "UNKNOWN",
        "cpu_clocks_hz": {"values": list(CLOCKS), "label": "Assumption", "note": "exploration values; not the firmware setting"},
        "C_bounds": {"values": list(C_BOUNDS), "label": "Assumption (C)"},
        "cpu_bounds": cpu_bounds,
    },
    "workloads": {},
}
rows = []
for workload, (k, groups) in WORKLOADS.items():
    s2_accesses = 7 + 2 * groups
    s3_accesses = 8 + 2 * groups
    dense_s3_accesses = 8 + 1.75 * groups
    s2_n = s2_accesses / groups
    s3_n = s3_accesses / groups
    dense_n = dense_s3_accesses / groups
    sensitivities = []
    for c in C_BOUNDS:
        sensitivities.append({
            "C": c,
            "label": "Assumption (C)",
            "S2_f_cpu_break_even_hz": c / (s2_n * t_min),
            "S3_f_cpu_break_even_hz": c / (s3_n * t_min),
            "S3_dense_f_cpu_break_even_hz": c / (dense_n * t_min),
            "direction": "FPGA path can be faster if configured f_cpu < f_cpu_break_even; CPU path is faster if configured f_cpu > f_cpu_break_even.",
        })
    cpu_times = []
    for arm in ("S0", "S1", "S4"):
        b = cpu_bounds[arm]
        for clock in CLOCKS:
            cpu_times.append({"arm": arm, "clock_hz": clock, "clock_label": "Assumption", "T_CPU_LOW_seconds": b["C_LOW"] / clock, "T_CPU_HIGH_seconds": b["C_HIGH"] / clock, "label": "Analytical bound"})
    report["workloads"][workload] = {
        "K": k,
        "G": groups,
        "Model_W": {"S2_accesses": s2_accesses, "S3_accesses": s3_accesses, "S3_dense_accesses": dense_s3_accesses, "S2_accesses_per_group": s2_n, "S3_accesses_per_group": s3_n, "S3_dense_accesses_per_group": dense_n},
        "Model_M": {"S2_accesses_per_call": 7, "S3_accesses_per_call": 8, "requires_bus_master_or_DMA": True, "status": "UNSOURCED"},
        "T_CPU": cpu_times,
        "T_F_LOW": {"S2": "PENDING_SOURCE: dynamic driver instructions per workload unavailable", "S3": "PENDING_SOURCE: dynamic driver instructions per workload unavailable", "formula": "n_access_per_group x t_min + CPU_driver_instructions_per_group at C_LOW"},
        "T_F_HIGH": "UNKNOWN: C40 setting and asynchronous bridge synchronization latency are unknown",
        "f_cpu_break_even": sensitivities,
        "verdicts": {"S2_vs_S4": "NOT DETERMINED", "S3_vs_best_CPU": "NOT DETERMINED", "direction": "UNKNOWN"},
    }
    for clock in CLOCKS:
        for arm in ("S0", "S1", "S4"):
            b = cpu_bounds[arm]
            rows.append({"label": "Analytical bound", "workload": workload, "K": k, "G": groups, "arm": arm, "clock_hz": clock, "clock_label": "Assumption", "C_LOW": b["C_LOW"], "C_HIGH": b["C_HIGH"], "T_CPU_LOW_seconds": b["C_LOW"] / clock, "T_CPU_HIGH_seconds": b["C_HIGH"] / clock, "T_F_LOW": "PENDING_SOURCE", "verdict": "NOT DETERMINED", "direction": "UNKNOWN"})
    for sensitivity in sensitivities:
        rows.append({"label": sensitivity["label"], "workload": workload, "K": k, "G": groups, "arm": "S2/S3 Model W", "clock_hz": "NOT APPLICABLE", "clock_label": "Assumption", "C_LOW": sensitivity["C"], "C_HIGH": "NOT APPLICABLE", "T_CPU_LOW_seconds": "NOT APPLICABLE", "T_CPU_HIGH_seconds": "NOT APPLICABLE", "T_F_LOW": "PENDING_SOURCE", "verdict": "NOT DETERMINED", "direction": sensitivity["direction"], "S2_f_cpu_break_even_hz": sensitivity["S2_f_cpu_break_even_hz"], "S3_f_cpu_break_even_hz": sensitivity["S3_f_cpu_break_even_hz"], "S3_dense_f_cpu_break_even_hz": sensitivity["S3_dense_f_cpu_break_even_hz"]})

(ROOT / "results/thresholds_final.json").write_text(json.dumps(report, indent=2) + "\n")
with (ROOT / "results/thresholds_final.csv").open("w", newline="") as handle:
    fields = sorted({key for row in rows for key in row})
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
print(json.dumps({"json": "results/thresholds_final.json", "csv": "results/thresholds_final.csv", "status": report["status"]}, indent=2))
