#!/usr/bin/env python3
"""Generate Phase 6 energy and area reports without unsourced measurements."""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RTL_BLOCKS = (
    "design_a_unpack",
    "design_a_fused_mac_lane",
    "design_a_top",
    "design_int6_translator",
)
ARMS = ("S0", "S1", "S1b", "S2", "S3", "S4")


def yosys_stats(log_path: Path) -> dict:
    text = log_path.read_text(errors="replace")
    cells = [int(value) for value in re.findall(r"^\s+(\d+) cells$", text, re.MULTILINE)]
    flops = [int(value) for value in re.findall(r"^\s+(\d+) \$_DFF", text, re.MULTILINE)]
    has_stats = "Printing statistics" in text
    lines = text.splitlines()
    stat_lines = [index + 1 for index, line in enumerate(lines) if "Printing statistics" in line]
    line_range = f"{stat_lines[0]}-{stat_lines[-1]}" if stat_lines else "NOT RUN"
    memory_reported = [f"{index + 1}: {line.strip()}" for index, line in enumerate(lines) if re.search(r"\$mem|\$_MEM", line)]
    multiplier_reported = [f"{index + 1}: {line.strip()}" for index, line in enumerate(lines) if re.search(r"\$mul|\$_MUL", line)]
    return {"generic_cells": cells[0] if cells else (0 if has_stats else "UNKNOWN"), "lut4_cells": cells[-1] if len(cells) > 1 else (0 if has_stats else "UNKNOWN"), "flops": max(flops) if flops else 0, "ram_bits": "not reported in stat output" if not memory_reported else memory_reported, "multiplier_usage": "not reported in stat output" if not multiplier_reported else multiplier_reported, "memory_multiplier_log_line_range": line_range}


def main() -> None:
    project = yaml.safe_load((ROOT / "config/project.yaml").read_text())
    energy_config = yaml.safe_load((ROOT / project["phase6"]["energy_model"]).read_text())
    cost_config = yaml.safe_load((ROOT / "config/cost_model.yaml").read_text())
    energy_path = ROOT / project["phase6"]["energy"]
    area_path = ROOT / project["phase6"]["area"]
    code_size_path = ROOT / "results/code_size.json"
    logs_dir = ROOT / project["phase6"]["logs"]
    logs_dir.mkdir(parents=True, exist_ok=True)
    event_formulas = {
        "S0": "C_S0*e_cycle + A_S0_sram*e_sram + F_S0_flash*e_flash",
        "S1": "C_S1*e_cycle + A_S1_sram*e_sram + F_S1_flash*e_flash",
        "S1b": "C_S1b*e_cycle + A_S1b_sram*e_sram + F_S1b_flash*e_flash",
        "S2": "C_S2*e_cycle + A_S2_sram*e_sram + F_S2_flash*e_flash + B_S2*e_bus + P_S2*e_poll + G*e_fabric",
        "S3": "C_S3*e_cycle + A_S3_sram*e_sram + F_S3_flash*e_flash + B_S3*e_bus + P_S3*e_poll + G*e_fabric",
        "S4": "C_S4*e_cycle + A_S4_sram*e_sram + F_S4_flash*e_flash",
    }
    cpu_cycles = json.loads((ROOT / "results/cpu_cycles.json").read_text())
    bus_ops = json.loads((ROOT / "results/bus_ops.json").read_text())
    instruction_counts = {
        "S0": cpu_cycles["arms"].get("S0", {}).get("instruction_count_total", "PENDING_SOURCE"),
        "S1": cpu_cycles["arms"].get("S1", {}).get("instruction_count_total", "PENDING_SOURCE"),
        "S1b": cpu_cycles["arms"].get("S1b", {}).get("instruction_count_total", "PENDING_SOURCE"),
        "S2": cpu_cycles["arms"].get("S2-software-parts", {}).get("instruction_count_total", "PENDING_SOURCE"),
        "S3": "PENDING_SOURCE: no dedicated S3 CPU disassembly artifact",
        "S4": "PENDING_SOURCE: no dedicated S4 disassembly artifact",
    }
    driver_access_counts = {
        "S2": bus_ops["operations"]["S2_translator"]["register_writes"] + bus_ops["operations"]["S2_translator"]["status_reads"] + bus_ops["operations"]["S2_translator"]["result_reads"],
        "S3": bus_ops["operations"]["S3_fused_dot"]["register_writes"] + bus_ops["operations"]["S3_fused_dot"]["status_reads"] + bus_ops["operations"]["S3_fused_dot"]["result_reads"],
    }
    cycle_values = {
        "1v": cost_config["energy"]["derived_cpu_cycle_energy_1v"]["value"],
        "1v1": cost_config["energy"]["derived_cpu_cycle_energy_1v1"]["value"],
    }
    rows = []
    for arm in ARMS:
        is_cpu_arm = arm in ("S0", "S1", "S1b", "S4")
        rows.append({
            "label": "Analytical",
            "arm": arm,
            "energy_formula": event_formulas[arm],
            "cpu_instruction_count": instruction_counts[arm],
            "driver_active_access_count": driver_access_counts.get(arm, "NOT APPLICABLE"),
            "cycles_1v": "PENDING_SOURCE" if is_cpu_arm else "UNKNOWN",
            "energy_1v_pJ": "PENDING_SOURCE" if is_cpu_arm else "UNKNOWN",
            "cycles_1v1": "PENDING_SOURCE" if is_cpu_arm else "UNKNOWN",
            "energy_1v1_pJ": "PENDING_SOURCE" if is_cpu_arm else "UNKNOWN",
            "energy_per_operation": "PENDING_SOURCE" if is_cpu_arm else "UNKNOWN",
            "energy_per_whole_model": "PENDING_SOURCE" if is_cpu_arm else "UNKNOWN",
            "relative_ratio": "e_fabric/e_cycle and phi" if arm in ("S2", "S3") else "NOT RUN",
            "status": "PENDING_SOURCE" if is_cpu_arm else "UNKNOWN",
            "reason": "Cortex-M4 TRM instruction-cycle table is required before cycles x e_cycle can be computed." if is_cpu_arm else "Fabric dynamic energy, bus-transfer energy, flash energy, and phi are NEEDS_HUMAN_SOURCE.",
        })
    with energy_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    yosys = shutil.which("yosys")
    area_log = logs_dir / "area_yosys.log"
    if yosys is None:
        tool_status = "NOT RUN"
        tool_version = "NOT RUN"
        area_stats = {block: {"generic_cells": "UNKNOWN", "lut4_cells": "UNKNOWN", "flops": "UNKNOWN", "ram_bits": "UNKNOWN", "multiplier_usage": "UNKNOWN"} for block in RTL_BLOCKS}
    else:
        version = subprocess.run([yosys, "--version"], capture_output=True, text=True, check=False)
        tool_status = "AVAILABLE"
        tool_version = version.stdout.strip()
        area_stats = {}
        for block in RTL_BLOCKS:
            log = logs_dir / f"yosys_{block}.log"
            area_stats[block] = yosys_stats(log) if log.is_file() else {"generic_cells": "UNKNOWN", "lut4_cells": "UNKNOWN", "flops": "UNKNOWN", "ram_bits": "UNKNOWN", "multiplier_usage": "UNKNOWN"}
    area = {
        "label": "Synthesized",
        "status": "Synthesized (generic Yosys, not mapped to EOS S3)" if yosys is not None else "NOT RUN",
        "target_library": "generic Yosys and LUT4 mapping",
        "yosys": {"status": tool_status, "version": tool_version},
        "blocks": {block: {"status": "Synthesized (generic Yosys, not mapped to EOS S3)", **area_stats[block]} for block in RTL_BLOCKS},
        "eos_s3_pnr": "NOT RUN",
        "cpu_added_code_size_bytes": "pending: see results/code_size.json",
        "energy_latency_comparison": "NOT RUN: Phase 5 provides symbolic latency thresholds and Phase 6 absolute energy is UNKNOWN",
        "raw_logs": [str((logs_dir / f"yosys_{block}.log").relative_to(ROOT)) for block in RTL_BLOCKS],
        "energy_model_status": energy_config["measurement_status"],
    }
    area_path.write_text(json.dumps(area, indent=2) + "\n")
    expected_elfs = {"S0": ROOT / "tflm_project/benchmarks/phase3_S0.elf", "S1": ROOT / "tflm_project/benchmarks/phase3_S1.elf", "S3_or_S2": ROOT / "tflm_project/benchmarks/phase3_S2.elf"}
    code_size = {"label": "Measured (build artifact)", "status": "NOT RUN", "tool": "arm-none-eabi-size", "arms": {}}
    for arm, elf in expected_elfs.items():
        if elf.is_file():
            output = subprocess.run(["arm-none-eabi-size", str(elf)], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1].split()
            code_size["arms"][arm] = {"elf": str(elf.relative_to(ROOT)), "text_bytes": int(output[0]), "status": "Measured (build artifact)"}
        else:
            code_size["arms"][arm] = {"elf": str(elf.relative_to(ROOT)), "text_bytes": "NOT RUN", "status": "NOT RUN: dedicated microbenchmark ELF absent"}
    if all(item["status"] == "Measured (build artifact)" for item in code_size["arms"].values()):
        code_size["status"] = "PASS"
    code_size_path.write_text(json.dumps(code_size, indent=2) + "\n")
    memory_bounds = json.loads((ROOT / "results/phase4_memory_bounds.json").read_text())
    energy_thresholds = {
        "label": "Analytical",
        "absolute_energy": "UNKNOWN",
        "formulas": event_formulas,
        "threshold_variables": ["e_fabric / e_cycle", "phi"],
        "S2_vs_best_cpu": "UNKNOWN: retain ratio threshold in e_fabric/e_cycle and phi until fabric, bus, flash, and stall sources are supplied",
        "S3_vs_best_cpu": "UNKNOWN: retain ratio threshold in e_fabric/e_cycle and phi until fabric, bus, flash, and stall sources are supplied",
        "numeric_thresholds": "NOT RUN: Cortex-M4 cycle table and non-CPU event energies unavailable",
        "real_instruction_counts": {arm: data.get("instruction_count_total", "NOT RUN") for arm, data in cpu_cycles["arms"].items()},
        "fpga_arm_cpu_instruction_counts": instruction_counts,
        "fpga_arm_driver_active_access_counts": driver_access_counts,
        "cpu_cycle_energy": {"1.0V_pJ_per_cycle": cycle_values["1v"], "1.1V_pJ_per_cycle": cycle_values["1v1"], "label": "Analytical"},
        "source_bus_counts": {arm: bus_ops["operations"][arm] for arm in ("S2_translator", "S3_fused_dot")},
        "weight_fetch_counts": memory_bounds["totals"],
        "exploration_range": {"values": "log-spaced 1..100", "label": "Assumption: exploration range, not a prediction", "plot": "NOT RUN: symbolic non-energy parameters prevent a numeric surface"},
    }
    (ROOT / "results/energy_thresholds.json").write_text(json.dumps(energy_thresholds, indent=2) + "\n")
    latency_thresholds = json.loads((ROOT / "results/breakeven.json").read_text())
    comparison_path = ROOT / "results/phase6_comparison.csv"
    with comparison_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("arm", "latency_threshold", "energy_threshold", "generic_cells", "lut4_cells", "flops", "ram_bits", "added_code_bytes"))
        writer.writeheader()
        for arm in ARMS:
            latency = "S2/S3 symbolic thresholds in results/breakeven.json" if arm in ("S2", "S3") else "pending"
            stats = area_stats.get("design_a_top", {}) if arm == "S3" else {}
            code_arm = "S3_or_S2" if arm == "S2" else arm
            writer.writerow({"arm": arm, "latency_threshold": latency, "energy_threshold": "symbolic in results/energy_thresholds.json", "generic_cells": stats.get("generic_cells", "pending"), "lut4_cells": stats.get("lut4_cells", "pending"), "flops": stats.get("flops", "pending"), "ram_bits": stats.get("ram_bits", "pending"), "added_code_bytes": code_size["arms"].get(code_arm, {}).get("text_bytes", "pending")})
    print(json.dumps({"energy": str(energy_path), "energy_thresholds": "results/energy_thresholds.json", "area": str(area_path), "comparison": str(comparison_path), "code_size": str(code_size_path), "area_status": area["status"]}, indent=2))


if __name__ == "__main__":
    main()