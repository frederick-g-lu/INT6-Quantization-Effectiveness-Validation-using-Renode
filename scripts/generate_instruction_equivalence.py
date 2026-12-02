#!/usr/bin/env python3
"""Generate sourced instruction-equivalence and timing-status artifacts."""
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
ARMS = ("S0", "S1", "S1b", "S2-software-parts")


def cycle_expression(classes: dict[str, int]) -> tuple[str, bool]:
    terms = []
    unresolved = []
    for name, count in classes.items():
        if name in ("load", "store"):
            terms.append(f"{count}*2b")
        elif name == "multiply_accumulate":
            terms.append(f"{count}*1")
        else:
            unresolved.append(f"{count}*{name}")
    terms.extend(unresolved)
    return " + ".join(terms) if terms else "0", bool(unresolved)


def main() -> None:
    cost = yaml.safe_load((ROOT / "config/cost_model.yaml").read_text())
    cpu_cycles = json.loads((ROOT / "results/cpu_cycles.json").read_text())
    driver_loops = json.loads((ROOT / "results/phase3_fpga_microbenchmark_instruction_counts.json").read_text())
    instr_report = {
        "label": "Analytical",
        "status": "PARTIAL_SOURCED",
        "source": "results/cpu_cycles.json",
        "cycle_source": "docs/sources/DDI0439B_cortex_m4_r0p0_trm.pdf, Table 3-1, section 3.3.1, printed page 3-4; transcription: docs/sources/arm-cortex-m4-trm-timing.txt",
        "zero_wait_state_sram_assumed": True,
        "zero_wait_state_quote": cost["cpu"]["instruction_class_cycles"]["quote"],
        "class_cycles": {
            "load": {"expression": "2b", "status": "SOURCED", "quote": cost["cpu"]["sram_load_cycles"]["quote"]},
            "store": {"expression": "2b", "status": "SOURCED", "quote": cost["cpu"]["sram_store_cycles"]["quote"]},
            "multiply_accumulate": {"expression": "1", "status": "SOURCED", "quote": '"MLA Rd, Rn, Rm" | 1'},
            "branch": {"expression": None, "status": "PENDING_SOURCE", "quote": None},
            "other": {"expression": None, "status": "PENDING_SOURCE", "quote": "Mixed classes; no single quoted row"},
            "unpack": {"expression": None, "status": "PENDING_SOURCE", "quote": "Specific SBFX/SXTB16 timing row not supplied"},
        },
        "arms": {},
    }
    for arm in ARMS:
        data = cpu_cycles["arms"].get(arm, {})
        loops = []
        for loop in data.get("instruction_loops", []):
            expression, unresolved = cycle_expression(loop.get("instruction_classes", {}))
            loops.append({
                "instruction_count": loop.get("instruction_count"),
                "instruction_classes": loop.get("instruction_classes", {}),
                "cycle_expression": expression,
                "cycles_per_loop_iteration": "PENDING_SOURCE" if unresolved else expression,
                "status": "PENDING_SOURCE" if unresolved else "Analytical",
            })
        instr_report["arms"][arm] = {
            "instruction_count_total": data.get("instruction_count_total", "PENDING_SOURCE"),
            "loops": loops,
            "cycles_per_group": "PENDING_SOURCE: branch/other/unpack timing is not quoted",
        }
    instr_path = ROOT / "results/instr_counts.json"
    existing_instr = json.loads(instr_path.read_text()) if instr_path.exists() else None
    if existing_instr and "arms" in existing_instr and "S1_pkhbt" in existing_instr["arms"]:
        instr_report = existing_instr
    instr_path.write_text(json.dumps(instr_report, indent=2) + "\n")

    bus = json.loads((ROOT / "results/bus_ops.json").read_text())
    model_w = bus["data_movement_models"]["Model_W"]["workloads"]
    model_m = bus["data_movement_models"]["Model_M"]["workloads"]
    t_min = cost["bridge"]["minimum_access_time_seconds"]["value"]
    t_min_source = cost["bridge"]["minimum_access_time_seconds"]["source"]
    thresholds = {
        "label": "Analytical",
        "status": "PENDING_SOURCE",
        "source": ["results/instr_counts.json", "results/bus_ops.json", "config/cost_model.yaml"],
        "t_min_seconds": {"value": t_min, "label": "Analytical", "source": t_min_source, "arithmetic": "1 / 10 MHz = 100 ns"},
        "firmware_renode_clock_requirement": "f_cpu used in firmware/Renode configuration must be reported with every result",
        "t_min_status": cost["bridge"]["minimum_access_time_seconds"]["status"],
        "t_min_interpretation": cost["bridge"]["minimum_access_time_seconds"]["interpretation"],
        "firmware_c40_hz": cost["bridge"]["firmware_c40_hz"]["value"],
        "cpu_side_driver_loop_instructions": {
            "S2": {"static_instructions_per_call": driver_loops["S2_translator"]["instruction_count_per_call_static"], "source": "results/phase3_fpga_microbenchmark_instruction_counts.json"},
            "S3": {"static_instructions_per_call": driver_loops["S3_fused"]["instruction_count_per_call_static"], "source": "results/phase3_fpga_microbenchmark_instruction_counts.json"},
        },
        "workloads": {},
    }
    for workload, length in WORKLOADS.items():
        groups = math.ceil(length / 4)
        access_s2 = bus["operations"]["S2_translator"]["register_writes"] + bus["operations"]["S2_translator"]["status_reads"] + bus["operations"]["S2_translator"]["result_reads"]
        access_s3 = bus["operations"]["S3_fused_dot"]["register_writes"] + bus["operations"]["S3_fused_dot"]["status_reads"] + bus["operations"]["S3_fused_dot"]["result_reads"]
        thresholds["workloads"][workload] = {
            "K": length,
            "groups": groups,
            "accesses_per_group": {"Model_W_S2": model_w[str(length)]["model_W"]["S2"]["accesses_per_group"], "Model_W_S3": model_w[str(length)]["model_W"]["S3"]["accesses_per_group"], "Model_W_S3_dense": model_w[str(length)]["model_W"]["S3"]["dense_packed_S3_accesses_per_group"], "Model_M_S2": model_m[str(length)]["model_M"]["S2"]["accesses_per_group"], "Model_M_S3": model_m[str(length)]["model_M"]["S3"]["accesses_per_group"]},
            "cpu_cycles_per_group": {"S2": "PENDING_SOURCE", "S3": "PENDING_SOURCE"},
            "cpu_side_driver_loop_instructions": {
                "S2": {"dynamic_executed_instructions_per_workload": "PENDING_SOURCE", "static_objdump_call_body_reference": driver_loops["S2_translator"]["instruction_count_per_call_static"], "includes": "setup, pointer/data-loop instructions, status polling iterations, register writes, and result/read-back operations; per-workload ExecutedInstructions was not captured"},
                "S3": {"dynamic_executed_instructions_per_workload": "PENDING_SOURCE", "static_objdump_call_body_reference": driver_loops["S3_fused"]["instruction_count_per_call_static"], "includes": "setup, pointer/data-loop instructions, status polling iterations, register writes, and result/read-back operations; per-workload ExecutedInstructions was not captured"},
            },
            "cpu_instruction_counts_per_group": {
                "S0": instr_report["arms"]["S0"]["instruction_loops"][0]["instruction_count"] * 2,
                "S1": instr_report["arms"]["S1"]["instruction_loops"][1]["instruction_count"],
                "S1_pkhbt": instr_report["arms"]["S1_pkhbt"]["instruction_loops"][0]["instruction_count"],
                "S1b": instr_report["arms"]["S1b"]["instruction_loops"][0]["instruction_count"] * 4,
                "unpack": instr_report["arms"]["S2-software-parts"]["instruction_loops"][0]["instruction_count"] * 4,
                "label": "Analytical instruction count, not CPU cycles",
            },
            "best_cpu_C_instruction_count": instr_report["arms"]["S1_pkhbt"]["instruction_loops"][0]["instruction_count"],
            "best_cpu_cycles_per_group": "PENDING_SOURCE",
            "Model_W_sensitivity": {},
            "f_cpu_break_even": {
                "S2": {"formula": "f_cpu_break_even = cycles_cpu_per_group / (n_access_per_group x t_min)", "cycle_value": "PENDING_SOURCE", "sensitivity_table": "Model_W_sensitivity"},
                "S3": {"formula": "f_cpu_break_even = cycles_cpu_per_group / (n_access_per_group x t_min)", "cycle_value": "PENDING_SOURCE", "sensitivity_table": "Model_W_sensitivity"},
                "formula": "f_cpu_break_even = cycles_cpu_per_group / (n_access_per_group x t_min)",
                "reason": "Branch, mixed-other, and unpack instruction timing is not fully quoted; S3 CPU disassembly is absent.",
            },
            "cycle_based_thresholds": "PENDING_SOURCE",
            "verdict": {"S2": "PENDING_SOURCE", "S3": "PENDING_SOURCE"},
            "direction": {"S2": "UNKNOWN", "S3": "UNKNOWN"},
            "latency": "PENDING_SOURCE",
            "break_even_length": "PENDING_SOURCE",
        }
        n_s2 = (7 + 2 * groups) / groups
        n_s3 = (8 + 2 * groups) / groups
        n_s3_dense = (8 + 1.75 * groups) / groups
        for c in (10, 12, 16, 22):
            thresholds["workloads"][workload]["Model_W_sensitivity"][str(c)] = {
                "label": "Assumption (C)",
                "C_instruction_equivalent": c,
                "S2_f_cpu_break_even_hz": c / (n_s2 * t_min),
                "S3_f_cpu_break_even_hz": c / (n_s3 * t_min),
                "S3_dense_f_cpu_break_even_hz": c / (n_s3_dense * t_min),
                "direction": "FPGA path can be faster if configured f_cpu < f_cpu_break_even; CPU path is faster if configured f_cpu > f_cpu_break_even.",
                "formula": "f_cpu_break_even = C / (n_access_per_group x t_min)",
            }
    threshold_path = ROOT / "results/thresholds_instr_equiv.json"
    threshold_path.write_text(json.dumps(thresholds, indent=2) + "\n")

    latency_path = ROOT / "results/latency.csv"
    with latency_path.open("w", newline="") as handle:
        fields = ("label", "arm", "workload", "K", "latency_cycles", "time", "status", "inputs")
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for arm in ("S0", "S1", "S1b", "S2", "S3", "S4"):
            for workload, length in WORKLOADS.items():
                writer.writerow({
                    "label": "Analytical",
                    "arm": arm,
                    "workload": workload,
                    "K": length,
                    "latency_cycles": "PENDING_SOURCE",
                    "time": "PENDING_SOURCE",
                    "status": "PENDING_SOURCE",
                    "inputs": "results/instr_counts.json; results/thresholds_instr_equiv.json; sourced bridge t_min; missing branch/unpack/S3 cycle inputs",
                })

    breakeven = {
        "label": "Analytical",
        "status": "PENDING_SOURCE",
        "source": "results/thresholds_instr_equiv.json",
        "break_even_length": "PENDING_SOURCE",
        "cycle_based_thresholds": "PENDING_SOURCE",
        "reason": "CPU cycles per group are incomplete because branch, mixed-other, and unpack instruction timings are not fully quoted; bridge write/read/setup costs remain null.",
        "whole_network": "PENDING_SOURCE: activation spatial MAC totals are unavailable",
    }
    (ROOT / "results/breakeven.json").write_text(json.dumps(breakeven, indent=2) + "\n")

    model_shapes = json.loads((ROOT / "results/model_shapes.json").read_text())
    whole_network = {
        "label": "Analytical",
        "status": "PENDING_SOURCE",
        "input_size": 128,
        "widths": {},
        "reason": "Only sourced parameters may be summed; complete activation spatial MAC totals are absent from the manifest and CPU cycle totals remain incomplete.",
    }
    for width in ("0.25", "0.5", "1.0"):
        whole_network["widths"][width] = {
            "status": "PENDING_SOURCE",
            "layer_count_in_manifest": len(model_shapes["widths"].get(width, [])),
            "whole_network_latency": "PENDING_SOURCE",
            "whole_network_energy_1v": "PENDING_SOURCE",
            "whole_network_energy_1v1": "PENDING_SOURCE",
        }
    (ROOT / "results/whole_network_timing.json").write_text(json.dumps(whole_network, indent=2) + "\n")
    print(json.dumps({"instr_counts": str(instr_path), "thresholds": str(threshold_path), "latency": str(latency_path), "breakeven": "results/breakeven.json", "whole_network": "results/whole_network_timing.json", "status": "PENDING_SOURCE"}, indent=2))


if __name__ == "__main__":
    main()
