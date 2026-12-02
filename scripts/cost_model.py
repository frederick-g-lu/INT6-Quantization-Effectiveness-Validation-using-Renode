#!/usr/bin/env python3
"""Generate Phase 5 latency/break-even artifacts without unsourced costs."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKLOADS = {
    "stem": 27,
    "depthwise": 9,
    "pointwise_small": 32,
    "pointwise_medium": 512,
    "pointwise_large": 1024,
    "fc": 1024,
}
ARMS = ("S0", "S1", "S1b", "S2", "S3", "S4")


def main() -> None:
    config_path = ROOT / "config/cost_model.yaml"
    config = yaml.safe_load(config_path.read_text())
    project_config = yaml.safe_load((ROOT / "config/project.yaml").read_text())
    missing = []
    for section in ("cpu", "bridge", "fabric", "setup"):
        for name, item in config[section].items():
            if isinstance(item, dict) and item.get("value") is None:
                missing.append(f"{section}.{name}")
    cpu_cycles = json.loads((ROOT / "results/cpu_cycles.json").read_text())
    real_cpu_counts = {arm: item.get("instruction_count_total", "NOT RUN") for arm, item in cpu_cycles["arms"].items()}
    if any(item.get("a") == "NOT RUN" or item.get("b") == "NOT RUN" for item in cpu_cycles["arms"].values()):
        missing.append("results/cpu_cycles.json coefficients")
    bus_ops = json.loads((ROOT / "results/bus_ops.json").read_text())
    if bus_ops["comparison"]["python_peripheral_counters"] == "NOT RUN":
        missing.append("Python peripheral bus counters")
    if bus_ops["comparison"]["renode_peripheral_access_log"] == "NOT RUN":
        missing.append("Renode peripheral access log")
    reason = "Absolute times are NOT RUN because symbolic CPU coefficients or sourced bridge costs are unavailable: " + ", ".join(missing)
    latency_path = ROOT / project_config["phase5"]["latency"]
    with latency_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("label", "arm", "workload", "K", "latency_cycles", "time", "status", "reason"))
        writer.writeheader()
        for arm in ARMS:
            for workload, length in WORKLOADS.items():
                writer.writerow({"label": "Analytical", "arm": arm, "workload": workload, "K": length, "latency_cycles": "NOT RUN", "time": "NOT RUN", "status": "NOT RUN", "reason": reason})
    bus_s2 = bus_ops["operations"]["S2_translator"]
    bus_s3 = bus_ops["operations"]["S3_fused_dot"]
    acceptance_gaps = [
        "Phase 3 acceptance unmet: cpu_cycles.json has no a,b cost coefficients and Renode instruction-counter cross-check is NOT RUN.",
        "Phase 4 acceptance unmet: Python peripheral counters and Renode peripheral access-log counts are NOT RUN; source-level counts are verification pending.",
        "Phase 4 acceptance unmet: bare-metal microbenchmark Renode run is NOT RUN because the finite Renode process hung without UART or access logs.",
    ]
    thresholds = {}
    for workload, length in WORKLOADS.items():
        groups = (length + 3) // 4
        cpu_best = "min(a_S0 + b_S0*K, a_S1 + b_S1*K, a_S4 + b_S4*K)"
        thresholds[workload] = {
            "K": length,
            "groups_G": groups,
            "source_bus_counts": {
                "S2": {"register_writes": bus_s2["register_writes"], "bridge_reads": bus_s2["status_reads"] + bus_s2["result_reads"], "polls": bus_s2["status_reads"], "verification": "verification pending"},
                "S3": {"register_writes": bus_s3["register_writes"], "bridge_reads": bus_s3["status_reads"] + bus_s3["result_reads"], "polls": bus_s3["status_reads"], "verification": "verification pending"},
            },
            "cpu_symbol": cpu_best,
            "S2_vs_best_cpu": {
                "condition": "U_S2 + 5*c_w + 2*c_r + G*c_f + P*c_p + (a_S4 + b_S4*K) < " + cpu_best,
                "c_w_threshold_cycles_per_access": "(" + cpu_best + " - U_S2 - 2*c_r - G*c_f - P*c_p - a_S4 - b_S4*K) / 5",
                "c_r_threshold_cycles_per_access": "(" + cpu_best + " - U_S2 - 5*c_w - G*c_f - P*c_p - a_S4 - b_S4*K) / 2",
                "fabric_threshold_cycles_per_group": "(" + cpu_best + " - U_S2 - 5*c_w - 2*c_r - P*c_p - a_S4 - b_S4*K) / G",
                "poll_threshold_cycles_per_poll": "(" + cpu_best + " - U_S2 - 5*c_w - 2*c_r - G*c_f - a_S4 - b_S4*K) / P",
            },
            "S3_vs_best_cpu": {
                "condition": "U_S3 + 6*c_w + 2*c_r + G*c_f + P*c_p < " + cpu_best,
                "c_w_threshold_cycles_per_access": "(" + cpu_best + " - U_S3 - 2*c_r - G*c_f - P*c_p) / 6",
                "c_r_threshold_cycles_per_access": "(" + cpu_best + " - U_S3 - 6*c_w - G*c_f - P*c_p) / 2",
                "fabric_threshold_cycles_per_group": "(" + cpu_best + " - U_S3 - 6*c_w - 2*c_r - P*c_p) / G",
                "poll_threshold_cycles_per_poll": "(" + cpu_best + " - U_S3 - 6*c_w - 2*c_r - G*c_f) / P",
            },
            "numeric_threshold_status": "NOT RUN: CPU a,b and cost parameters unavailable",
            "below_one_cycle_case": "NOT EVALUABLE until numeric threshold is available; if any threshold is below 1 Assumption cycle/access, classify as no speedup independent of assumptions.",
        }
    exploration = [round(math.exp(math.log(1) + index * (math.log(100) - math.log(1)) / 8), 6) for index in range(9)]
    breakeven = {
        "acceptance_gaps": acceptance_gaps,
        "primary_result": "closed-form break-even thresholds",
        "label": "Analytical",
        "status": "SYMBOLIC",
        "parameters": {"c_w": "bridge write cycles/access", "c_r": "bridge read cycles/access", "c_f": "fabric cycles/group", "c_p": "poll cost/call", "U_S2": "S2 setup cycles", "U_S3": "S3 setup cycles", "a_S0_b_S0_a_S1_b_S1_a_S4_b_S4": "CPU coefficients from disassembly times cost table"},
        "real_disassembly_instruction_counts": {"label": "Analytical", "counts": real_cpu_counts, "source": "results/cpu_cycles.json", "use": "counts are exact ELF disassembly totals; per-K loop selection remains symbolic where multiple loop paths exist"},
        "minimum_physical_cycles_per_access": {"value": 1, "label": "Assumption", "meaning": "requested lower-bound comparison, not a sourced hardware fact"},
        "workloads": thresholds,
        "idealized_bound": {"label": "Analytical", "S2_vs_S4": "equal per-inference cost", "conclusion": "S2 cannot beat S4 on latency when transfer cost is zero and fabric cost is minimum."},
        "exploration_range": {"values_cycles_per_access": exploration, "label": "Assumption: exploration range, not a prediction"},
        "whole_network": "NOT RUN: selected reduced model's complete activation spatial cost list is unavailable",
    }
    breakeven_path = ROOT / project_config["phase5"]["breakeven"]
    breakeven_path.write_text(json.dumps(breakeven, indent=2) + "\n")
    sweep_status = {"label": "Analytical", "status": "NOT RUN", "reason": "Exploration points are recorded, but numeric surfaces require CPU coefficients and cost parameters.", "plots": "NOT RUN", "exploration_range": "Assumption: exploration range, not a prediction"}
    sweep_path = ROOT / project_config["phase5"]["sweep_status"]
    sweep_path.write_text(json.dumps(sweep_status, indent=2) + "\n")
    sweep_dir = ROOT / "results/sweeps"
    sweep_dir.mkdir(parents=True, exist_ok=True)
    (sweep_dir / "NOT_RUN.md").write_text("# Phase 5 Sweeps\n\nStatus: NOT RUN. Cost-model values and justified parameter ranges are unavailable.\n")
    print(json.dumps({"latency": str(latency_path), "breakeven": str(breakeven_path), "sweeps": "NOT RUN", "reason": reason}, indent=2))


if __name__ == "__main__":
    main()