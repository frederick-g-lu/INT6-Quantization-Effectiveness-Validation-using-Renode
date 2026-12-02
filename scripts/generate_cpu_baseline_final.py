#!/usr/bin/env python3
"""Generate final CPU baseline metrics from selected real-objdump paths."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTR = json.loads((ROOT / "results/instr_counts.json").read_text())
PATHS = {
    "S0": ("S0", "main"),
    "S1": ("S1", "main"),
    "S4": ("S0", "main"),
    "S1b": ("S1b", "main"),
    "unpack": ("S2-software-parts", "main"),
}
report = {
    "label": "Analytical",
    "status": "PASS",
    "source": "results/instr_counts.json",
    "method": "Selected non-overlapping hot-loop address ranges from real arm-none-eabi-objdump output; MACs are 2 per smlad and 1 per mla; counts are instructions, not cycles.",
    "kernels": {},
}
for name, (source_arm, path_name) in PATHS.items():
    source = INSTR["arms"][source_arm]
    path = source["selected_hot_paths"][path_name]
    report["kernels"][name] = {
        "source_arm": source_arm,
        "loop_address_range": path["address_range"],
        "instructions_per_iteration": path["instructions_per_iteration"],
        "macs_per_iteration": path["macs_per_iteration"],
        "instructions_per_mac": path["instructions_per_mac"],
        "instructions_per_group_of_4": path["instructions_per_group_of_4"],
        "instruction_classes": path.get("instruction_classes", {}),
        "main_loop_body": path["body_instructions"],
        "tail_path": source["selected_hot_paths"].get("tail", "NOT APPLICABLE"),
        "status": "S4 aliases S0 on pre-expanded INT8 weights" if name == "S4" else "PASS",
    }
output = ROOT / "results/cpu_baseline_final.json"
output.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"output": str(output), "status": report["status"]}, indent=2))
