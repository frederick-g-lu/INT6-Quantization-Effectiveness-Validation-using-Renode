#!/usr/bin/env python3
"""Render the final research report README from generated artifacts."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

def read_json(name: str) -> dict:
    return json.loads((ROOT / "results" / name).read_text())

def read_csv(name: str) -> list[dict]:
    with (ROOT / "results" / name).open(newline="") as handle:
        return list(csv.DictReader(handle))

coverage = read_json("phase3_vector_coverage.json")
baseline = read_json("cpu_baseline_final.json")
bus = read_json("bus_ops.json")
thresholds = read_json("thresholds_final.json")
energy = read_csv("energy.csv")
area = read_json("area.json")
phase7 = read_json("phase7_correctness.json")
config = yaml.safe_load((ROOT / "config/cost_model.yaml").read_text())

baseline_rows = []
for name, data in baseline["kernels"].items():
    baseline_rows.append(f"| {name} | {data['loop_address_range']} | {data['instructions_per_group_of_4']} | {data['macs_per_iteration']} | {data['instructions_per_mac']} | {data['status']} |")

workload_rows = []
for name, data in thresholds["workloads"].items():
    workload_rows.append(f"| {name} | {data['K']} | {data['G']} | {data['verdicts']['S2_vs_S4']} | {data['verdicts']['S3_vs_best_CPU']} | {data['T_F_LOW']['S2']} | {data['T_F_LOW']['S3']} |")

energy_status = ", ".join(f"{row['arm']}: {row['status']}" for row in energy)
model_w = bus["data_movement_models"]["Model_W"]["workloads"]
model_m = bus["data_movement_models"]["Model_M"]["workloads"]
access_rows = []
for key, data in model_w.items():
    access_rows.append(f"| {key} | {data['G']} | {data['model_W']['S2']['accesses_per_group']} | {data['model_W']['S3']['accesses_per_group']} | {data['model_W']['S3']['dense_packed_S3_accesses_per_group']} | {data['model_M']['S2']['accesses_per_group']} | {data['model_M']['S3']['accesses_per_group']} |")

report = f"""# INT6 Quantization Effectiveness Validation Using Renode

Author: AUTHOR_TO_FILL

## Abstract

This report evaluates whether FPGA INT6 translation or fused unpack-plus-MAC
can lower total system cost relative to CPU execution after transfer, setup, and
result-return costs. The tested scope includes the CPU INT8, optimized CPU INT6,
CPU-plus-translator, fused FPGA, resident expanded-weight CPU, and reference
naive CPU paths. The method combines exact golden-vector correctness, real ARM
objdump instruction counts, source-level driver access counts, and explicit
lower/upper cost bounds. The generated evidence contains {coverage['vector_count']}
golden vectors, with required padding, edge, pointwise, and real-model coverage
reported as {coverage['status']}. The whole-network latency outcome is Not
determined: CPU cycle conversion, dynamic driver instruction counts, bridge
synchronization, and complete activation totals are unavailable. Absolute FPGA
energy is UNKNOWN. Generic Yosys synthesis is available, but EOS S3 place-and-
route is NOT RUN. No physical hardware measurement exists.

## Introduction and Research Question

Weights are stored as INT6 (four codes per 24-bit word). The Cortex-M4F has no
native 6-bit operations, so it must unpack INT6 to INT8 before multiplying.
Question: is the total time and energy lower if an FPGA performs the
INT6-to-INT8 translation or fused unpack-plus-MAC than if the CPU does
everything, once all transfer, setup, and result-return costs are included?

## Method

The workload list comes from the MobileNetV1 manifest and the golden-vector
artifact. Correctness is gated before any performance interpretation. CPU
instruction counts come from selected real `arm-none-eabi-objdump` loop ranges;
they are instruction counts, not cycles. Model W treats the fabric as a
Wishbone slave with CPU data movement. Model M preserves the pointer API, which
requires an unsourced fabric bus-master or DMA path. Timing bounds use the
saved cost-model statuses and do not claim hardware timing.

## Results

### CPU Baselines

| Arm | Loop range | Instructions/group | MACs/group | Instructions/MAC | Status |
| --- | --- | ---: | ---: | ---: | --- |
{chr(10).join(baseline_rows)}

The old byte-load report is retained as SUPERSEDED evidence in
`results/instr_counts_weak_baseline.json`.

### Data Movement

| Workload | G | Model W S2/group | Model W S3/group | Dense S3/group | Model M S2/group | Model M S3/group |
| --- | ---: | --- | --- | --- | --- | --- |
{chr(10).join(access_rows)}

Model W verification is NOT RUN because the microbenchmark uses Model M. The
corrected Model M Renode run reports {bus['data_movement_models']['Model_M']['renode_log_access_count']} parsed fabric accesses, {bus['data_movement_models']['Model_M']['renode_log_write_count']} writes,
and {bus['data_movement_models']['Model_M']['renode_log_read_count']} reads;
STATUS done was observed. Python internal counter readback is NOT RUN.

### Thresholds and Verdicts

| Workload | K | G | S2 vs S4 | S3 vs best CPU | S2 f* cycle result | S3 f* cycle result |
| --- | ---: | ---: | --- | --- | --- | --- |
{chr(10).join(workload_rows)}

The Model W sensitivity table uses C values explicitly labeled Assumption (C).
Its direction is: the FPGA path can be faster if configured CPU frequency is
below f*, while the CPU path is faster if it is above f*. Dynamic driver
instruction counts per workload remain PENDING_SOURCE.

### CPU INT6 Versus INT8

S0 and S1 instruction counts are reported in the CPU Baselines table. The
LOW/HIGH cycle bounds are Assumption-based; unsourced SBFX, SXTB16, SMLAD,
PKHBT, and branch timing prevent a hardware-cycle conclusion. Memory traffic
benefit remains UNKNOWN because weight residency is not sourced.

### Energy and Area

Energy statuses are: {energy_status}. The sourced CPU cycle-energy derivations
are {config['energy']['derived_cpu_cycle_energy_1v']['value']} pJ/cycle at
1.0 V and {config['energy']['derived_cpu_cycle_energy_1v1']['value']} pJ/cycle
at 1.1 V, under typical reference-board CoreMark conditions rather than this
project's kernels. Area status is {area['status']}; the target is
{area['target_library']}. EOS S3 PnR is {area['eos_s3_pnr']}.

## Discussion and Conclusion

The outcome is **Not determined**. The data establishes bit-exact kernel and
RTL/Python-path correctness, selected objdump instruction counts, source-level
bus counts, generic synthesis, and a corrected Model M Renode access log. It
does not establish a speedup, a no-speedup result, a conditional winner, an
absolute FPGA energy comparison, or whole-network latency.

Per-workload verdicts for {", ".join(thresholds['workloads'].keys())} are NOT
DETERMINED because no numeric FPGA upper bound and no complete CPU cycle
mapping are available. Structurally, S2 cannot be cheaper than S4 on the same
MAC if S4's expanded weights fit in memory, because S2 adds translation
transfers; memory fit is UNKNOWN. The FPGA time also has no upper bound because
configured C40 and asynchronous bridge synchronization latency are UNKNOWN.

## Limitations

- No hardware measurement exists.
- Renode instruction counts and wall time are not Cortex-M4 cycles.
- ARM cycle rows and the Wishbone clock limit were transcribed from a user summary and are unverified against damaged PDFs.
- SBFX, SXTB16, SMLAD, PKHBT, and taken-branch cycles are unsourced and only bounded by assumptions.
- `t_min` is a lower bound, not a measured bridge latency.
- No EOS S3 place-and-route was run.
- Fabric energy and absolute FPGA energy are UNKNOWN.
- Reduced-model end-to-end inference was NOT RUN; kernel-level correctness is separate.
- Model W assumes a fabric bus slave; no bus-master/DMA path is documented in `docs/sources/`.
- Dynamic driver instruction counts per workload are PENDING_SOURCE.

## Related Work and Novelty

The bounded novelty claim is methodological: the repository combines the
specified INT6 representation, software/RTL correctness checks, Renode
register-path validation, and generic synthesis artifacts. It does not claim
that INT6, MobileNet, FPGA acceleration, or Renode-based ML development
originated here. Mixed low-precision MCU quantization, PULP-NN/XpulpNN,
CMSIS-NN sub-byte kernels, FINN/Brevitas, QKeras, and hls4ml remain UNVERIFIED
and are excluded from claims.

## Reproducibility

Phase 2–7 commands and output locations are recorded in `results/run_log.md`.
The selected-model Phase 7 artifact is {phase7['status']}. `make reproduce` is
NOT RUN because no root reproduction target exists. The Phase 9 claims audit
is separate from this report.

## References

- `docs/sources/DDI0439B_cortex_m4_r0p0_trm.pdf` and its transcription, with source-status caveats above.
- `docs/sources/QL_EOS_S3_Sensor_Processing_Platform_Datasheet_V1.0_No_NDA_Required.pdf` and its transcription, with source-status caveats above.
- `docs/KERNEL_CONTRACT.md`.
- `docs/INT6_FORMAT.md`.
"""
(ROOT / "README.md").write_text(report)
print(json.dumps({"output": str(ROOT / "README.md"), "status": "rendered report"}, indent=2))
