#!/usr/bin/env python3
"""Render the Phase 8 README sections from generated result artifacts."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"


def load_json(name: str) -> dict:
    return json.loads((ROOT / "results" / name).read_text())


def load_yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / name).read_text())


def replace_section(text: str, name: str, body: str) -> str:
    begin = f"<!-- RESULTS:BEGIN {name} -->"
    end = f"<!-- RESULTS:END {name} -->"
    start = text.index(begin) + len(begin)
    finish = text.index(end, start)
    return text[:start] + "\n" + body.rstrip() + "\n" + text[finish:]


def available_label(row: dict) -> str:
    return row["label"] if row.get("status") not in {"NOT RUN", "PENDING_SOURCE", "UNKNOWN", "SYMBOLIC"} else ""


def render_abstract() -> str:
    return """### Abstract

This study asks whether the total time and energy of INT6 neural-network
weights are lower when an FPGA performs INT6-to-INT8 translation or fused
unpack-plus-MAC, after transfer, setup, and result-return costs are included.
The comparison scope is S0 CPU INT8, S1 optimized CPU INT6, S2 CPU plus FPGA
translation, and S3 fused FPGA unpack-plus-MAC; S4 CPU expansion once at load
is the required resident-weight baseline, and S1b is a reference-only naive
CPU implementation. The method multiplies exact operation, instruction,
bus, and fabric event counts are multiplied by a cost table, with unsourced
parameters kept explicit rather than filled from assumptions. The generated
latency artifact is NOT RUN because CPU cost coefficients, bridge costs, clock
values, and verified bus logs are unavailable. Therefore the headline result
is also NOT RUN: the evidence does not support a speedup, no-speedup, or
conditional whole-network decision. Energy is Analytical in formula form but
absolute energy is UNKNOWN because event energies and complete event counts are
not available. Area includes Synthesized generic-Yosys evidence for the
available RTL path, not EOS S3 place-and-route. No physical hardware
measurement exists; Renode results are functional validation and are not
cycle-accurate hardware timing."""


def render_decision() -> str:
    coverage = load_json("phase3_vector_coverage.json")
    instruction_counts = load_json("instr_counts.json")
    bus = load_json("bus_ops.json")
    thresholds = load_json("thresholds_instr_equiv.json")
    energy_thresholds = load_json("energy_thresholds.json")
    area = load_json("area.json")
    phase7 = load_json("phase7_correctness.json")
    cost = load_yaml("config/cost_model.yaml")
    counts = {name: instruction_counts["arms"][name]["instruction_count_total"] for name in ("S0", "S1", "S1_pkhbt", "S1b", "S2-software-parts")}
    s2_ops = bus["operations"]["S2_translator"]
    s3_ops = bus["operations"]["S3_fused_dot"]
    workloads = ", ".join(thresholds["workloads"].keys())
    first_workload = next(iter(thresholds["workloads"].values()))
    s2_driver = first_workload["cpu_side_driver_loop_instructions"]["S2"]["dynamic_executed_instructions_per_workload"]
    s3_driver = first_workload["cpu_side_driver_loop_instructions"]["S3"]["dynamic_executed_instructions_per_workload"]
    e1 = energy_thresholds["cpu_cycle_energy"]["1.0V_pJ_per_cycle"]
    e11 = energy_thresholds["cpu_cycle_energy"]["1.1V_pJ_per_cycle"]
    return f"""### Conclusion

#### Overall outcome

**Outcome: Not determined.** The decision rule cannot classify Speedup, No speedup, or Conditional because latency is `NOT RUN`, break-even thresholds and per-workload directions are `PENDING_SOURCE`, sweeps are `NOT RUN`, and whole-network totals are `PENDING_SOURCE`.

#### Established

Kernel correctness is established for the generated golden set: `{coverage['vector_count']}` vectors passed, and the required coverage cases are present. Exact disassembly counts are recorded as S0=`{counts['S0']}`, S1=`{counts['S1']}`, S1_pkhbt=`{counts['S1_pkhbt']}`, S1b=`{counts['S1b']}`, and unpack=`{counts['S2-software-parts']}` instructions. Source-level bus counts are recorded as S2=`{s2_ops['register_writes']}` register writes plus `{s2_ops['status_reads']}` status read plus `{s2_ops['result_reads']}` result read, and S3=`{s3_ops['register_writes']}` register writes plus `{s3_ops['status_reads']}` status read plus `{s3_ops['result_reads']}` result read; three-way verification is `{bus['three_way_verification']['status']}` because the corrected Renode log verifies Model M but Model W and Python counters remain unavailable. Dynamic executed-instruction counts for S2=`{s2_driver}` and S3=`{s3_driver}` per workload were not captured; setup, data loops, polling iterations, register traffic, and result/read-back are therefore `PENDING_SOURCE`. Every workload verdict is `PENDING_SOURCE` and every direction is `UNKNOWN` for {workloads}. The sourced M4 cycle-energy derivations are `{e1}` pJ/cycle at `1.0` V and `{e11}` pJ/cycle at `1.1` V, with the caveat that the source values are typical reference-board CoreMark conditions, not this project's kernels. Generic Yosys area is established as `{area['label']}`; EOS S3 place-and-route is `{area['eos_s3_pnr']}`.

#### Per-workload findings

No per-workload finding is established for {workloads} because no numeric threshold supports a verdict or direction.

#### Not established

The project does not establish a whole-network latency winner, an energy winner, an absolute FPGA energy value, a hardware speedup, EOS S3 utilization, or end-to-end reduced-model correctness; Phase 7 status is `{phase7['status']}`.

#### Limitations

No physical-board measurement exists. Renode validation is functional and is not Cortex-M4 cycle-accurate. The ARM cycle rows and the Wishbone clock limit were transcribed from a user summary and remain unverified against damaged source PDFs. CPU cycle conversion, bridge costs, event-energy parameters, complete activation totals, and whole-network timing remain unavailable or `PENDING_SOURCE`; the cost model preserves the ARM zero-wait-state and Wishbone source-status fields as `{cost['cpu']['instruction_class_cycles']['status']}` and `{cost['bridge']['wishbone_clock_hz']['status']}`.

Sources: `results/phase3_vector_coverage.json`, `results/instr_counts.json`, `results/bus_ops.json`, `results/thresholds_instr_equiv.json`, `config/cost_model.yaml`, `docs/sources/eos_s3_datasheet_v3.3d_p108-109.txt`, `results/area.json`, `results/phase7_correctness.json`."""


def render_latency() -> str:
    path = ROOT / "results" / "latency.csv"
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    lines = ["### Latency by Workload", "", "| Label | Arm | Workload | K | Latency cycles | Time | Status |", "| --- | --- | --- | ---: | --- | --- | --- |"]
    for row in rows:
        lines.append("| {label} | {arm} | {workload} | {K} | {latency_cycles} | {time} | {status} |".format(**{**row, "label": available_label(row)}))
    lines += ["", "Source: `results/latency.csv`; unavailable values remain `PENDING_SOURCE`."]
    return "\n".join(lines)


def render_energy() -> str:
    path = ROOT / "results" / "energy.csv"
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    lines = ["### Energy", "", "| Label | Arm | Energy per operation | Energy per whole model | Relative ratio | Status |", "| --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        lines.append("| {label} | {arm} | {energy_per_operation} | {energy_per_whole_model} | {relative_ratio} | {status} |".format(**{**row, "label": available_label(row)}))
    lines += ["", "Absolute energy is `UNKNOWN`; no physical-board power measurement is present."]
    return "\n".join(lines)


def render_area() -> str:
    area = load_json("area.json")
    lines = ["### Area", "", f"Status: **{area.get('label', 'UNKNOWN')}**; {area.get('status', 'UNKNOWN')}.", "", "| Block | Generic cells | LUT4 cells | Flops | Status |", "| --- | ---: | ---: | ---: | --- |"]
    for name, block in area.get("blocks", {}).items():
        def value(key: str) -> str:
            item = block.get(key, "UNKNOWN")
            return str(item) if isinstance(item, (int, float)) else "UNKNOWN"
        lines.append(f"| {name} | {value('generic_cells')} | {value('lut4_cells')} | {value('flops')} | {block.get('status', 'UNKNOWN')} |")
    lines += ["", f"EOS S3 place-and-route: **{area.get('eos_s3_pnr', 'UNKNOWN')}**. Generic synthesis is not EOS S3 utilization."]
    return "\n".join(lines)


def main() -> None:
    text = README.read_text()
    sections = {
        "ABSTRACT": render_abstract(),
        "DECISION": render_decision(),
        "LATENCY": render_latency(),
        "ENERGY": render_energy(),
        "AREA": render_area(),
    }
    for name, body in sections.items():
        text = replace_section(text, name, body)
    README.write_text(text)
    print(json.dumps({"readme": str(README), "sections": list(sections), "status": "rendered from results"}, indent=2))


if __name__ == "__main__":
    main()
