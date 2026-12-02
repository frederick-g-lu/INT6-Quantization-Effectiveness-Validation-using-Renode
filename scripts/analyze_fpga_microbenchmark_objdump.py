#!/usr/bin/env python3
"""Extract S2/S3 CPU-side driver loop evidence from the microbenchmark objdump."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBJ = ROOT / "results/logs/phase4_fpga_microbenchmark_objdump.txt"


def parse_main() -> list[dict]:
    text = OBJ.read_text()
    body = text.split("60000110 <main>:\n", 1)[1].split("6000021c:", 1)[0]
    pattern = re.compile(r"^([0-9a-f]+):\s+[0-9a-f ]+\s+([a-z][a-z0-9.]*)\s*(.*)$")
    rows = []
    for line in body.splitlines():
        match = pattern.match(line)
        if match:
            rows.append({"address": int(match.group(1), 16), "mnemonic": match.group(2), "text": line.strip()})
    return rows


def section(rows: list[dict], start: int, end: int) -> dict:
    selected = [row for row in rows if start <= row["address"] <= end]
    classes = Counter()
    for row in selected:
        mnemonic = row["mnemonic"]
        if mnemonic.startswith("ldr"):
            classes["load"] += 1
        elif mnemonic.startswith("str"):
            classes["store"] += 1
        elif mnemonic.startswith("b"):
            classes["branch"] += 1
        elif mnemonic in {"cmp", "cbz", "cbnz"}:
            classes["compare"] += 1
        else:
            classes["pointer_loop_other"] += 1
    return {
        "address_range": f"0x{start:x}-0x{end:x}",
        "instruction_count": len(selected),
        "instruction_classes": dict(classes),
        "instructions": [row["text"] for row in selected],
    }


def main() -> None:
    rows = parse_main()
    s2 = section(rows, 0x60000168, 0x600001a8)
    s3 = section(rows, 0x600001ac, 0x60000208)
    outer = section(rows, 0x60000168, 0x6000020e)
    workloads = [27, 9, 32, 512, 1024, 1024]
    report = {
        "label": "Analytical",
        "status": "PASS",
        "source": "results/logs/phase4_fpga_microbenchmark_objdump.txt",
        "workload_counts": workloads,
        "groups_per_workload": {str(count): (count + 3) // 4 for count in sorted(set(workloads))},
        "S2_translator": {
            "address_range": s2["address_range"],
            "instruction_count_per_call_static": s2["instruction_count"],
            "instruction_classes_per_call_static": s2["instruction_classes"],
            "per_group_expression": f"{s2['instruction_count']} / ceil(N/4)",
            "quote": s2["instructions"],
            "components": "register writes, source/destination/count/control stores, pointer/load instructions, status polling loop, CYCLES read-back, and counter instrumentation",
        },
        "S3_fused": {
            "address_range": s3["address_range"],
            "instruction_count_per_call_static": s3["instruction_count"],
            "instruction_classes_per_call_static": s3["instruction_classes"],
            "per_group_expression": f"{s3['instruction_count']} / ceil(N/4)",
            "quote": s3["instructions"],
            "components": "register writes to DOT_WEIGHT_ADDR, DOT_ACTIVATION_ADDR, DOT_GROUP_COUNT, DOT_ACC_IN, CTRL, status polling loop, DOT_RESULT read-back, and counter instrumentation",
        },
        "outer_workload_loop": outer,
        "interpretation": "Static CPU instruction counts from the ELF; polling-loop body count is shown, but dynamic poll iterations are not inferred.",
    }
    output = ROOT / "results/phase3_fpga_microbenchmark_instruction_counts.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": report["status"], "S2_static": s2["instruction_count"], "S3_static": s3["instruction_count"]}, indent=2))


if __name__ == "__main__":
    main()
