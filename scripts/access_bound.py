#!/usr/bin/env python3
"""Compute a conditional bridge-access frequency bound without defaults."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=("S2", "S3"), required=True)
    parser.add_argument("--f-cpu-hz", type=float, default=None)
    parser.add_argument("--t-min-seconds", type=float, default=None)
    parser.add_argument("--n-access-per-group", type=float, default=None)
    parser.add_argument("--groups", type=float, default=None)
    parser.add_argument("--cpu-cycles-per-group", type=float, default=None)
    parser.add_argument("--output", default="results/access_bound.json")
    args = parser.parse_args()

    bus = json.loads((ROOT / "results/bus_ops.json").read_text())
    cycles = json.loads((ROOT / "results/cpu_cycles.json").read_text())
    operation = bus["operations"]["S2_translator" if args.arm == "S2" else "S3_fused_dot"]
    access_count_per_call = operation["register_writes"] + operation["status_reads"] + operation["result_reads"]
    instruction_key = "S2-software-parts" if args.arm == "S2" else "S3"
    instruction_count = cycles["arms"].get(instruction_key, {}).get("instruction_count_total", "PENDING_SOURCE")
    n_access_per_group = args.n_access_per_group
    if n_access_per_group is None and args.groups is not None and args.groups > 0:
        n_access_per_group = access_count_per_call / args.groups

    break_even = None
    status = "PENDING_SOURCE"
    reason = "Provide t_min_seconds and CPU cycles per group from sourced timing evidence."
    if args.t_min_seconds is not None and args.cpu_cycles_per_group is not None and n_access_per_group is not None:
        break_even = args.cpu_cycles_per_group / (n_access_per_group * args.t_min_seconds)
        status = "Analytical"
        reason = "f_cpu = cycles_cpu_per_group / (n_access_per_group x t_min_seconds)"

    report = {
        "label": "Analytical",
        "status": status,
        "arm": args.arm,
        "f_cpu_used_hz": args.f_cpu_hz,
        "t_min_seconds": args.t_min_seconds,
        "n_access_per_group": n_access_per_group,
        "verified_driver_accesses_per_call": access_count_per_call,
        "disassembly_instruction_count_total": instruction_count,
        "cpu_cycles_per_group": args.cpu_cycles_per_group,
        "break_even_f_cpu_hz": break_even,
        "formula": "f_cpu = cycles_cpu_per_group / (n_access_per_group x t_min)",
        "reason": reason,
        "firmware_renode_clock_requirement": "The f_cpu used in firmware/Renode configuration must be reported with every result.",
        "source_files": ["results/bus_ops.json", "results/cpu_cycles.json", "t_min is PENDING_SOURCE unless supplied from docs/sources/"],
    }
    output = ROOT / args.output
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": status}, indent=2))


if __name__ == "__main__":
    main()