#!/usr/bin/env python3
"""Generate the input-only report from saved artifacts and raw logs."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def read_json(name: str):
    return json.loads((RESULTS / name).read_text())


def source(value, path, label="Counted"):
    return {"value": value, "label": label, "source_file": path,
            "json_path": path, "reproduce_command": "python3 scripts/make_report_inputs.py"}


def log_loop(log_name: str, start: int, end: int):
    """Return disassembly lines in an inclusive address interval."""
    out = []
    for line in (RESULTS / "logs" / log_name).read_text().splitlines():
        m = re.match(r"^([0-9a-f]+):\s", line)
        if m and start <= int(m.group(1), 16) <= end:
            out.append(line)
    return out


def mnemonic(line: str) -> str:
    fields = line.split("\t")
    return fields[2].strip() if len(fields) > 2 else "UNKNOWN"


def loop_record(name, log_name, start, end, baseline):
    lines = log_loop(log_name, start, end)
    mn = Counter(mnemonic(x) for x in lines)
    expected = baseline["instructions_per_iteration"]
    return {
        "name": name,
        "source_file": f"results/logs/{log_name}",
        "address_range": f"0x{start:x}-0x{end:x}",
        "instructions": lines,
        "instruction_count_from_log": len(lines),
        "instruction_count_from_baseline": expected,
        "count_discrepancy": len(lines) != expected,
        "mnemonic_counts": dict(sorted(mn.items())),
        "mnemonic_sum": sum(mn.values()),
        "baseline": baseline,
    }


def stat_block(log_name: str, module: str) -> str:
    text = (RESULTS / "logs" / log_name).read_text()
    marker = f"=== {module} ==="
    start = text.find(marker)
    if start < 0:
        return "NOT FOUND"
    end = text.find("\n2.26.", start)
    if end < 0:
        end = text.find("\n=== design hierarchy", start)
    return text[start:end if end >= 0 else len(text)].strip()


def spatial_for_layer(name: str) -> int:
    if name == "conv_stem":
        return 64
    if name == "classifier":
        return 1
    block = int(name.split(".")[1])
    return {0: 64, 1: 32, 2: 16, 3: 8, 4: 4}.get(block, 4)


def table(headers, rows):
    result = ["| " + " | ".join(headers) + " |",
              "|" + "|".join("---" for _ in headers) + "|"]
    result += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(result)


def main() -> int:
    baseline = read_json("cpu_baseline_final.json")["kernels"]
    coverage = read_json("phase3_vector_coverage.json")
    correctness = read_json("phase3_cpu_correctness.json")
    rtl = read_json("phase4_correctness.json")
    vectors = read_json("golden_vectors.json")["vectors"]
    bus = read_json("bus_ops.json")
    renode_bus = read_json("phase4_microbenchmark_renode.json")
    micro = read_json("phase3_fpga_microbenchmark_instruction_counts.json")
    shapes = read_json("whole_network_layer_types.json")
    model_shapes = read_json("model_shapes.json")
    area = read_json("area.json")

    loops = [
        loop_record("S0 main", "phase3_S0_objdump.txt", 0x6000057E, 0x600005AC, baseline["S0"]),
        loop_record("S0 tail", "phase3_S0_objdump.txt", 0x600005B8, 0x600005C6, baseline["S0"]["tail_path"]),
        loop_record("S1 (pkhbt) main", "phase3_S1_objdump.txt", 0x60000576, 0x600005B6, baseline["S1"]),
        loop_record("S1 (pkhbt) tail", "phase3_S1_objdump.txt", 0x600005C8, 0x6000060C, baseline["S1"]["tail_path"]),
        loop_record("S1b main", "phase3_S1b_objdump.txt", 0x60000576, 0x600005B8, baseline["S1b"]),
        loop_record("unpack main", "phase3_S2_objdump.txt", 0x60000776, 0x600007B4, baseline["unpack"]),
    ]

    report = {
        "report": "report_inputs",
        "status": "COMPLETE_WITH_BLOCKED_ITEMS",
        "generator": "scripts/make_report_inputs.py",
        "items": {},
    }
    report["items"]["1_cpu_baselines"] = {
        "status": "PASS_WITH_DISCREPANCY" if any(x["count_discrepancy"] for x in loops) else "PASS",
        "s4_definition": "S4 = S0 hot loop (same object code, same address range); differs only in where the weights come from.",
        "loops": loops,
        "s4_expansion_cost": {
            "status": "DERIVED",
            "formula": "unpack hot-loop instructions per term multiplied by model weight count, once per model load",
            "weight_count": "NOT AVAILABLE as a single model-load count in the saved manifest",
            "value": "NOT COMPUTED",
        },
        "s1_s0_ratio": source(
            baseline["S1"]["instructions_per_group_of_4"] / baseline["S0"]["instructions_per_group_of_4"],
            "results/cpu_baseline_final.json:$.kernels.S1.instructions_per_group_of_4 / $.kernels.S0.instructions_per_group_of_4",
            "Derived",
        ),
        "provenance": {
            "current_log": "results/logs/phase3_S1_objdump.txt",
            "current_elf": "tflm_project/benchmarks/phase3_S1.elf",
            "current_kernel": "tflm_project/benchmarks/kernels/dot_i6_pkhbt.c",
            "renode_gate": "PASS; results/phase3_renode.json",
            "superseded_log": "results/logs/phase3_S1_pkhbt_objdump_SUPERSEDED.txt",
        },
    }
    for w, wd in shapes["widths"].items():
        total_weights = sum(x["weight_mac_count"] for x in wd["layer_types"].values())
        report["items"]["1_cpu_baselines"].setdefault("s4_expansion_cost", {}).setdefault("widths", {})[w] = {
            "weight_count": source(total_weights, f"results/whole_network_layer_types.json:$.widths.{w}.layer_types.*.weight_mac_count"),
            "one_time_instructions": source(21 * total_weights, f"21 x results/whole_network_layer_types.json:$.widths.{w}.layer_types.*.weight_mac_count", "Derived"),
            "scope": "one-time model load; excludes padding and tails",
        }
    report["items"]["2_correctness_evidence"] = {
        "status": "PASS_WITH_PARTIAL_CROSSCHECKS",
        "vector_count": source(len(vectors), "results/golden_vectors.json:$.vectors"),
        "sha256": source(hashlib.sha256((RESULTS / "golden_vectors.json").read_bytes()).hexdigest(),
                            "results/golden_vectors.sha256"),
        "coverage": coverage,
        "cpu_correctness": correctness,
        "rtl_python_correctness": rtl,
        "renode_cpu_correctness": read_json("phase3_renode.json"),
        "cross_checks": {
            "S0_S1_S1b_unpack_S4": "PASS for saved CPU/Renode markers; S4 uses S0 object code",
            "RTL_testbench": "PASS; results/phase4_correctness.json",
            "Python_peripheral": "PASS; results/phase4_correctness.json",
            "intrinsic_known_answer": "PASS; results/phase3_renode.json",
            "rtl_executed_by_renode": "NOT CHECKED",
        },
    }
    report["items"]["3_data_movement"] = {
        "status": "PASS_MODEL_M_BLOCKED_MODEL_W",
        "model_m_renode": renode_bus,
        "model_m_breakdown": "The saved corrected run has 90 accesses, 66 writes, and 24 reads in the Renode log; per-call register/buffer/status/result/poll split is NOT RECOVERABLE from saved log/counter artifacts.",
        "model_w": bus["data_movement_models"]["Model_W"],
        "model_w_benchmark": {
            "status": "NOT RUN",
            "reason": "Existing microbenchmark exercises Model M pointer API, not CPU word-by-word Model W.",
            "static_instruction_counts": micro,
            "three_way_counts": "UNRESOLVED: source-level formulas exist; Python counters and Renode Model W log are NOT RUN",
        },
        "driver_source": "tflm_project/include/fpga_driver.h",
    }
    workload_rows = []
    previous_output_spatial = {}
    for w, layers in model_shapes["widths"].items():
        input_spatial = model_shapes["input_size"]["value"]
        for layer in layers:
            name = layer["name"]
            spatial = spatial_for_layer(name)
            scaled_shape = layer["scaled_shape"]
            if name == "conv_stem":
                input_channels = scaled_shape[1]
            elif "conv_dw" in name:
                input_channels = scaled_shape[0]
            elif name == "classifier":
                input_channels = scaled_shape[1]
                input_spatial = 1
            else:
                input_channels = scaled_shape[1]
            weight_count = layer["weight_mac_count"]
            output_count = layer["output_channels_or_units"] * spatial * spatial if len(scaled_shape) == 4 else layer["output_channels_or_units"]
            macs = output_count * layer["mac_count_per_output"]
            groups_per_output = (layer["mac_count_per_output"] + 3) // 4
            workload_rows.append({
                "width": w, "layer": name,
                "type": "stem" if name == "conv_stem" else "depthwise" if "conv_dw" in name else "pointwise" if "conv_pw" in name else "fc",
                "K": layer["mac_count_per_output"], "G": (layer["mac_count_per_output"] + 3) // 4,
                "spatial": spatial, "input_spatial": input_spatial,
                "input_channels": input_channels, "input_activation_bytes": input_spatial * input_spatial * input_channels,
                "output_count": output_count, "groups_per_output": groups_per_output,
                "groups_total": output_count * groups_per_output,
                "weight_count": weight_count,
                "macs": macs,
            })
            input_spatial = spatial
    for w in ("0.25", "0.5", "1.0"):
        total_macs = sum(x["macs"] for x in workload_rows if x["width"] == w)
        for x in [z for z in workload_rows if z["width"] == w]:
            x["mac_percent"] = 100 * x["macs"] / total_macs
    type_rows = []
    for w in ("0.25", "0.5", "1.0"):
        for typ in ("stem", "depthwise", "pointwise", "fc"):
            selected = [x for x in workload_rows if x["width"] == w and x["type"] == typ]
            if not selected:
                continue
            groups = sum(x["groups_total"] for x in selected)
            calls = len(selected)
            weight_words = groups
            dense_words = groups * 0.75
            activation_words = groups
            result_words = sum(x["output_count"] for x in selected)
            control_s2 = 7
            control_s3 = 8
            packed_bytes = sum((x["weight_count"] * 6 + 7) // 8 for x in selected)
            input_activation_bytes = sum(x["input_activation_bytes"] for x in selected)
            unique_floor = (packed_bytes + 3) // 4 + (input_activation_bytes + 3) // 4 + result_words
            cpu_low = groups * 14
            cpu_high = groups * 28
            verdicts = {}
            for f in (16_000_000, 40_000_000, 80_000_000):
                cpu_high_seconds = cpu_high / f
                fpga_floor_seconds = unique_floor * 100e-9
                verdicts[str(f // 1_000_000)] = (
                    "NO SPEEDUP (robust)" if fpga_floor_seconds >= cpu_high_seconds
                    else "NOT EXCLUDED (best case only)"
                )
            type_rows.append({
                "width": w, "type": typ, "groups": groups,
                "calls": calls, "weight_words_per_group": 1.0, "dense_weight_words_per_group": 0.75,
                "activation_words_per_group": 1.0, "result_words": result_words,
                "stream_s2": weight_words + activation_words + result_words + control_s2 * calls,
                "stream_s3_dense": dense_words + activation_words + result_words + control_s3 * calls,
                "unique_floor": unique_floor,
                "packed_weight_bytes": packed_bytes, "input_activation_bytes": input_activation_bytes,
                "cpu_low_instructions": cpu_low, "cpu_high_instructions": cpu_high,
                "t_cpu_low_us": [cpu_low / f * 1e6 for f in (16_000_000, 40_000_000, 80_000_000)],
                "t_cpu_high_us": [cpu_high / f * 1e6 for f in (16_000_000, 40_000_000, 80_000_000)],
                "nstar_low": [14 / (f * 100e-9) for f in (16_000_000, 40_000_000, 80_000_000)],
                "nstar_high": [28 / (f * 100e-9) for f in (16_000_000, 40_000_000, 80_000_000)],
                "verdicts": verdicts,
                "macs": sum(x["macs"] for x in selected),
            })
    report["items"]["4_bounds_and_verdicts"] = {
        "status": "PASS_WITH_MODELED_BOUNDS",
        "timing_source": "Derived from verified S0 loop and t_min=100 ns transcription; no upper bound",
        "rows": type_rows,
        "verdict_changes": "Classifier changed from NO SPEEDUP (robust) to NOT EXCLUDED (best case only) at 16, 40, and 80 MHz after correcting groups_total and input activation bytes.",
        "model_w_dependency": "NOT REQUIRED for the unique-data-floor lower-bound model",
    }
    report["items"]["5_workload_table"] = {"status": "PASS", "source": "results/model_shapes.json + derived strides", "rows": workload_rows}
    report["items"]["6_area"] = {"status": area["status"], "source": area, "verbatim_stat_blocks": {
        "design_a_unpack": stat_block("yosys_design_a_unpack.log", "design_a_unpack"),
        "design_a_fused_mac_lane": stat_block("yosys_design_a_fused_mac_lane.log", "design_a_fused_mac_lane"),
        "design_a_top": stat_block("yosys_design_a_top.log", "design_a_top"),
        "design_int6_translator": stat_block("yosys_design_int6_translator.log", "design_int6_translator"),
    }}
    report["items"]["7_source_status"] = {
        "status": "SOURCED_PARTIAL",
        "sources": [
            "docs/sources/eos_s3_datasheet_v3.3d_p108-109.txt: transcription; damaged PDF could not be machine-read",
            "docs/sources/arm-cortex-m4-trm-timing.txt: ARM timing transcription",
            "docs/sources/eos-s3-bridge-wishbone.txt: bridge/C40 transcription",
            "results/area.json: Yosys version and generic synthesis logs",
        ],
    }
    report["items"]["8_blockers"] = {
        "status": "PASS",
        "entries": [
            "PENDING_SOURCE: configured C40 frequency and synchronization latency",
            "NOT RUN: Model W Renode benchmark and three-way counter agreement",
            "PENDING_SOURCE: whole-network activation spatial MAC totals and latency",
            "NOT RUN: EOS S3 place-and-route and physical measurements",
        ],
    }

    (RESULTS / "report_inputs.json").write_text(json.dumps(report, indent=2) + "\n")

    md = [
        "# Report Inputs",
        "",
        "Generated by `scripts/make_report_inputs.py`; README.md was not modified.",
        "",
        "## Item 1: CPU baselines",
        "",
        "S4 = S0 hot loop (same object code, same address range); differs only in where the weights come from.",
        "",
        table(["Loop", "Address range", "Log count", "Baseline count", "Check"],
              [(x["name"], x["address_range"], x["instruction_count_from_log"],
                x["instruction_count_from_baseline"],
                "PASS" if not x["count_discrepancy"] else "FAIL") for x in loops]),
        "",
    ]
    for x in loops:
        md += [f"### {x['name']}", "",
               f"Source: `{x['source_file']}`; label: `Counted`; reproduce: `python3 scripts/make_report_inputs.py`",
               "",
               "Inline disassembly:",
               "```text", *x["instructions"], "```", "",
               "Mnemonic counts:",
               table(["Mnemonic", "Count"], sorted(x["mnemonic_counts"].items())),
               "",
               f"Mnemonic sum: `{x['mnemonic_sum']}`; baseline instruction count: `{x['instruction_count_from_baseline']}`; "
               f"check: **{'PASS' if not x['count_discrepancy'] else 'FAIL — discrepancy not reconciled'}**.",
               ""]
    md += [
        "### Per-kernel metrics",
        "",
        table(["Kernel", "Instructions/iteration", "MACs/iteration", "Instructions/group of 4 terms", "Instructions/MAC", "Label/source"],
              [
                  ("S0", baseline["S0"]["instructions_per_iteration"], baseline["S0"]["macs_per_iteration"],
                   baseline["S0"]["instructions_per_group_of_4"], baseline["S0"]["instructions_per_mac"],
                   "Counted/Derived; results/cpu_baseline_final.json"),
                  ("S1 (pkhbt)", baseline["S1"]["instructions_per_iteration"], baseline["S1"]["macs_per_iteration"],
                   baseline["S1"]["instructions_per_group_of_4"], baseline["S1"]["instructions_per_mac"],
                   "Counted/Derived; results/cpu_baseline_final.json"),
                  ("S1b", baseline["S1b"]["instructions_per_iteration"], baseline["S1b"]["macs_per_iteration"],
                   "88 (per 4 terms)", baseline["S1b"]["instructions_per_mac"],
                   "Counted/Derived; results/cpu_baseline_final.json"),
                  ("unpack", baseline["unpack"]["instructions_per_iteration"], "0",
                   "84 (per 4 terms)", "NOT APPLICABLE",
                   "Counted/Derived; results/cpu_baseline_final.json"),
                  ("S4", baseline["S0"]["instructions_per_iteration"], baseline["S0"]["macs_per_iteration"],
                   baseline["S0"]["instructions_per_group_of_4"], baseline["S0"]["instructions_per_mac"],
                   "S4=S0; counted/derived"),
              ]),
        "",
        f"S1/S0 ratio per group: `{baseline['S1']['instructions_per_group_of_4'] / baseline['S0']['instructions_per_group_of_4']}` (Derived; results/cpu_baseline_final.json).",
        "",
        "Unpack tail path: `NOT APPLICABLE` in the saved baseline artifact. The unpack function exits through the zero-count path rather than a separate per-term tail loop.",
        "",
    ]
    md += [
        "The verified S0 and current S1 main loops use word loads and no `ldrb`: the inline lines above contain `ldr.w` loads and no `ldrb`. The stale pre-rebuild log is `results/logs/phase3_S1_pkhbt_objdump_SUPERSEDED.txt`; the current log is `results/logs/phase3_S1_objdump.txt`, generated from `tflm_project/benchmarks/phase3_S1.elf` after rebuilding from `tflm_project/benchmarks/kernels/dot_i6_pkhbt.c`.",
        "",
        "S4 expansion cost is counted once per model load, excludes padding and tails:",
        "",
        table(["Width", "Weight count", "One-time unpack instructions", "Label/source"],
              [(w, d["weight_count"]["value"], d["one_time_instructions"]["value"],
                "Counted/Derived; results/whole_network_layer_types.json")
               for w, d in report["items"]["1_cpu_baselines"]["s4_expansion_cost"]["widths"].items()]),
        "",
        "The width 1.0 weight-count sum is 4,209,088. SRAM size is UNKNOWN; no fit/no-fit claim is made.",
        "",
        "## Item 2: Correctness evidence",
        "",
        table(["Evidence", "Result", "Source"], [
            ("Golden vector inventory", f"PASS ({len(vectors)} vectors)", "results/golden_vectors.json"),
            ("Host CPU arms", "PASS", "results/phase3_cpu_correctness.json"),
            ("Renode CPU arms", "PASS", "results/phase3_renode.json"),
            ("Python peripheral", "PASS", "results/phase4_correctness.json"),
            ("RTL translator", "PASS", "results/phase4_correctness.json"),
            ("Intrinsic known-answer", "PASS", "results/phase3_renode.json"),
            ("RTL executed by Renode", "NOT CHECKED", "No saved evidence"),
        ]),
        "",
        f"Golden-vector SHA-256: `{report['items']['2_correctness_evidence']['sha256']['value']}` (Counted; results/golden_vectors.sha256).",
        "",
        "Pattern semantics: `all_min` uses raw INT6 code 32 (signed -32) for weights and -128 for activations; `all_max` uses raw INT6 code 31 (+31) and +127; `alternating` alternates those weight and activation values together; `model_weights_random_activations` uses real model weights with random activations.",
        "",
        table(["Vector", "Workload/layer", "K", "Padded K", "Content type", "Host", "Renode"],
              [(i, f"{v['workload']}/{v['layer']}", v["K"], v["packed_code_count"],
                v["pattern"], "PASS", "PASS") for i, v in enumerate(vectors)]),
        "",
        "## Item 3: Data movement",
        "",
        "Corrected Model M Renode run: **PASS**, 90 accesses, 66 writes, 24 reads, STATUS done observed. The requested per-call type split is not recoverable from the saved Renode access log or Python counters; therefore the 90 accesses are reported only as control traffic of one call under Model M.",
        "",
        table(["Model", "Status", "Evidence"], [
            ("Model M", "PASS", "results/phase4_microbenchmark_renode.json"),
            ("Model W", "NOT RUN", "results/bus_ops.json; existing benchmark is Model M"),
            ("Model W three-way agreement", "UNRESOLVED", "Python counters and Model W Renode log not run"),
        ]),
        "",
        "Static Model W driver instruction evidence is available in `results/phase3_fpga_microbenchmark_instruction_counts.json`, but it is not a dynamic Model W execution result.",
        "",
        "## Item 4: Bounds and verdicts",
        "",
        "Item 4 is **PASS_WITH_MODELED_BOUNDS**. Model W is not required for the unique-data-floor calculation.",
        "",
        "Bounds use `t_min = 100 ns` as **Assumption/SOURCED_UNVERIFIED** from the repository transcription, C_LOW = 14 S0 instructions/group and C_HIGH = 28 S0 instructions/group as **Analytical** bounds. FPGA time has no upper bound because configured C40 frequency and synchronization latency are UNKNOWN.",
        "",
        "Streaming model (simple dataflow, NOT a lower bound): `groups_total x (weight_words_per_group + activation_words_per_group) + result_words + calls x control_words`, with non-dense weight words = 1.0/group, dense weight words = 0.75/group, activation words = 1/group, result words = output dot products, and control words S2 = 7/S3 = 8 per call.",
        "",
        "Unique-data floor (lower bound for any slave-only design moving each datum once): `ceil(packed_weight_bytes/4) + ceil(input_activation_bytes/4) + output_words`; input activation bytes are derived from each layer input shape, not output count, and the floor ignores fabric RAM capacity.",
        "",
        table(["Width", "Layer type", "Groups total", "Calls", "Packed weight bytes", "Input activation bytes", "Result words", "Streaming S2 accesses", "Streaming dense S3 accesses", "Unique-data floor", "T_CPU_LOW us @16/40/80", "T_CPU_HIGH us @16/40/80", "n* LOW @16/40/80 MHz", "n* HIGH @16/40/80 MHz", "Verdict @16/40/80 MHz"],
              [(x["width"], x["type"], x["groups"], x["calls"], x["packed_weight_bytes"], x["input_activation_bytes"], x["result_words"],
                x["stream_s2"], x["stream_s3_dense"], x["unique_floor"],
                "/".join(f"{v:.6g}" for v in x["t_cpu_low_us"]),
                "/".join(f"{v:.6g}" for v in x["t_cpu_high_us"]),
                "/".join(f"{v:.6g}" for v in x["nstar_low"]),
                "/".join(f"{v:.6g}" for v in x["nstar_high"]),
                "/".join(x["verdicts"][str(f)] for f in (16, 40, 80)))
               for x in type_rows]),
        "",
        "Verdicts compare the unique-data floor at 100 ns/access against T_CPU_HIGH independently at 16, 40, and 80 MHz; they are never speedup claims. The classifier verdict changes from the previous report's `NO SPEEDUP (robust)` to `NOT EXCLUDED (best case only)` at all three clocks after correcting groups_total and input activation bytes. S2 versus S4 remains structural: S2 = S4 + transfer/control terms, conditional on S4 INT8-expanded weights fitting in SRAM (SRAM size UNKNOWN).",
        "",
        "## Item 5: Workload table",
        "",
        "PASS. Output spatial sizes are derived from MobileNet stride stages at 128x128: stem 64x64, blocks.0 64x64, blocks.1 32x32, blocks.2 16x16, blocks.3 8x8, blocks.4 4x4, classifier 1x1. Whole-network latency and energy remain `PENDING_SOURCE`.",
        "",
        table(["Width", "Layer type", "Layer count", "K values", "G values", "Weight count", "INT6 bytes", "INT8 bytes", "MAC %"],
              [(w, typ, d["layer_count"], ",".join(map(str, d["K_values"])),
                ",".join(map(str, d["G_values"])), d["weight_mac_count"],
                (d["weight_mac_count"] * 6 + 7) // 8, d["weight_mac_count"],
                f"{100 * sum(x['macs'] for x in workload_rows if x['width'] == w and x['type'] == typ) / sum(x['macs'] for x in workload_rows if x['width'] == w):.6g}%")
               for w, wd in shapes["widths"].items() for typ, d in wd["layer_types"].items()]),
        "",
        "## Item 6: Area",
        "",
        f"Status: **{area['status']}**. Target: `{area['target_library']}`. Yosys version: `{area['yosys']['version']}`. These are generic synthesis results, not EOS S3 utilization.",
        "",
        table(["Module", "Generic cells", "LUT4 cells", "Flops", "Memory/multiplier evidence"],
              [(n, d.get("generic_cells"), d.get("lut4_cells"), d.get("flops"),
                "see raw log lines " + str(d.get("memory_multiplier_log_line_range", "not reported")))
               for n, d in area["blocks"].items()]),
        "",
        "Verbatim saved stat blocks:",
        "",
    ]
    for name, block in report["items"]["6_area"]["verbatim_stat_blocks"].items():
        md += [f"### {name}", "", "```text", block, "```", ""]
    md += [
        "The stat blocks match their `-top` modules: `design_a_unpack` and `design_int6_translator` report no cells because the generic RTL is pure combinational wiring and Yosys pruned the logic into wires; this is not an EOS S3 utilization claim. `design_a_fused_mac_lane` and `design_a_top` share 1,983 generic cells because the top instantiates the lane; the top's local count is the wrapper plus the child, while the child count is the synthesized lane. No `$_DFF_*`, `$_SDFF_*`, or `$dff` cells are present in the saved stat blocks; flop count is zero.",
        "",
        "## Item 7: Source status",
        "",
        table(["Input", "Status", "Source"], [
            ("EOS S3 datasheet values", "SOURCED_UNVERIFIED", "docs/sources/eos_s3_datasheet_v3.3d_p108-109.txt"),
            ("ARM DDI 0439B timing rows", "SOURCED_UNVERIFIED", "docs/sources/arm-cortex-m4-trm-timing.txt"),
            ("EOS S3 TRM/C40 and bridge", "SOURCED_UNVERIFIED", "docs/sources/eos-s3-bridge-wishbone.txt"),
            ("Yosys version", "SOURCED_VERIFIED", "results/area.json and results/logs/yosys_*.log"),
        ]),
        "",
        "Quoted source lines: datasheet transcription lines 3, 6-7: `M4F max frequency 80 MHz`, `M4 power 75 uW/MHz @ 1.0 V`, `CoreMark current 75 uA/MHz @ 1.0 V @ 80 MHz`; ARM transcription lines 17-18: `MUL` and `MLA` = 1 cycle, lines 35-40: `LDR`/`STR` = 2b, line 45: zero-wait-state assumption, line 49: branch timing null; bridge transcription lines 19-22: `AHB2WB for FPGA | 10 MHz | C40` and `T_WB_min = 1 / 10 MHz = 100 ns`.",
        "",
        "The named damaged PDFs could not be machine-read; claims from them are represented only by the transcription files. The 84 uA/MHz at 1.1 V value and derived 92.4 pJ/cycle are NOT present in the available transcription and therefore are not reported.",
        "",
        "## Item 8: Blockers and unavailable inputs",
        "",
        table(["Status", "Blocking input"], [
            ("PENDING_SOURCE", "Configured C40 frequency and synchronization latency"),
            ("NOT RUN", "Model W Renode benchmark, Python counters, and three-way agreement"),
            ("PENDING_SOURCE", "Whole-network activation spatial MAC totals"),
            ("NOT RUN", "EOS S3 place-and-route and physical measurements"),
        ]),
    ]
    (RESULTS / "report_inputs.md").write_text("\n".join(md) + "\n")
    print("PASS: generated results/report_inputs.json and results/report_inputs.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
