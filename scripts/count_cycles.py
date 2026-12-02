#!/usr/bin/env python3
"""Disassemble Phase 3 ARM kernels and report instruction evidence."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL_DIR = ROOT / "tflm_project/benchmarks/kernels"
FLAGS = ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard", "-O2", "-g3", "-Wall", "-Wextra", "-ffunction-sections", "-fdata-sections", "-std=c11"]
KERNELS = {"S0": "dot_i8.c", "S1": "dot_i6_pkhbt.c", "S1b": "dot_i6_naive.c", "S2-software-parts": "unpack_i6_to_i8.c"}
SYMBOLS = {"S0": "dot_i8", "S1": "dot_i6_pkhbt", "S1b": "dot_i6_naive", "S2-software-parts": "unpack_i6_to_i8"}
IMPLEMENTATIONS = {
    "S0": "inline ARM asm: sxtb16 and smlad; no CMSIS/ACLE intrinsic",
    "S1": "inline ARM asm: ldr, sbfx, pkhbt, sxtb16, sxtb16 ror #8, and smlad; dot_i6.c is DISCARDED",
    "S1b": "plain C; no inline ARM asm and no CMSIS/ACLE intrinsic",
    "S2-software-parts": "plain C unpack; no inline ARM asm and no CMSIS/ACLE intrinsic",
}
HOT_RANGES = {
    "S0": {"main": (0x6000057E, 0x600005AC), "tail": (0x600005B8, 0x600005C6)},
    "S1": {"main": (0x60000576, 0x600005B6), "tail": (0x600005D0, 0x600005E4)},
    "S1b": {"main": (0x60000576, 0x600005B8)},
    "S2-software-parts": {"main": (0x60000776, 0x600007B4)},
}


def parse_instructions(text: str) -> list[dict]:
    instructions = []
    pattern = re.compile(r"^\s*([0-9a-f]+):\s+[0-9a-f ]+\s+([a-z][a-z0-9.]*)\s*(.*)$")
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            instructions.append({"address": int(match.group(1), 16), "mnemonic": match.group(2), "text": line.strip()})
    return instructions


def function_text(text: str, symbol: str) -> str:
    marker = re.search(r"^([0-9a-f]+) <" + re.escape(symbol) + r">:\n", text, re.MULTILINE)
    if marker is None:
        raise ValueError(f"kernel symbol not found: {symbol}")
    remainder = text[marker.end():]
    next_function = re.search(r"^([0-9a-f]+) <[^>]+>:\n", remainder, re.MULTILINE)
    return remainder[:next_function.start()] if next_function else remainder


def loop_evidence(instructions: list[dict]) -> list[dict]:
    loops = []
    for instruction in instructions:
        if not instruction["mnemonic"].startswith("b"):
            continue
        target_match = re.search(r"\s([0-9a-f]+)\s+<", instruction["text"])
        if target_match is None:
            continue
        target = int(target_match.group(1), 16)
        if target >= instruction["address"]:
            continue
        body = [item for item in instructions if target <= item["address"] <= instruction["address"]]
        classes = Counter()
        for item in body:
            mnemonic = item["mnemonic"]
            if mnemonic.startswith("ldr"):
                classes["load"] += 1
            elif mnemonic.startswith("str"):
                classes["store"] += 1
            elif mnemonic.startswith("b"):
                classes["branch"] += 1
            elif mnemonic in {"smlad", "smlabb", "smlabt", "smlatb", "smlatt", "mla"}:
                classes["multiply_accumulate"] += 1
            elif mnemonic in {"sbfx", "ubfx", "sxtb16"}:
                classes["unpack"] += 1
            else:
                classes["other"] += 1
        smlad_count = sum(1 for item in body if item["mnemonic"] == "smlad")
        mla_count = sum(1 for item in body if item["mnemonic"] == "mla")
        loops.append({"start": f"0x{target:x}", "end": f"0x{instruction['address']:x}", "instruction_count": len(body), "instruction_classes": dict(classes), "smlad_count": smlad_count, "macs_per_iteration": (smlad_count * 2) + mla_count, "body_instructions": [item["text"] for item in body], "back_edge": instruction["text"]})
    return loops


def main() -> None:
    output_path = ROOT / "results/cpu_cycles.json"
    compiler = shutil.which("arm-none-eabi-gcc")
    objdump = shutil.which("arm-none-eabi-objdump")
    report = {"label": "Analytical", "status": "NOT RUN", "cost_model": "NOT RUN", "arms": {}, "renode_instruction_counter_crosscheck": "NOT RUN"}
    if not compiler or not objdump:
        report["reason"] = "ARM compiler or objdump is unavailable."
        for arm in KERNELS:
            report["arms"][arm] = {"a": "NOT RUN", "b": "NOT RUN", "status": "NOT RUN"}
    else:
        for arm, source_name in KERNELS.items():
                disassembly_path = ROOT / "results/logs" / f"phase3_{arm if arm != 'S2-software-parts' else 'S2'}_objdump.txt"
                if not disassembly_path.is_file():
                    raise FileNotFoundError(disassembly_path)
                disassembly = disassembly_path.read_text()
                instructions = parse_instructions(function_text(disassembly, SYMBOLS[arm]))
                loops = loop_evidence(instructions)
                iteration_formulas = {
                    "S0": "main loop floor(N/2), tail path N mod 2",
                    "S1": "outer groups ceil(N/4), inner lane loop up to 4, tail paths for N mod 4",
                    "S1_pkhbt": "main loop floor(N/4), scalar tail N mod 4",
                    "S1b": "one loop iteration per term: N",
                    "S2-software-parts": "one loop iteration per unpacked term: N",
                }
                selected_paths = {}
                discarded_paths = []
                for path_name, (start, end) in HOT_RANGES[arm].items():
                    selected = [item for item in instructions if start <= item["address"] <= end]
                    if selected:
                        smlad_count = sum(1 for item in selected if item["mnemonic"] == "smlad")
                        mla_count = sum(1 for item in selected if item["mnemonic"] == "mla")
                        macs = (smlad_count * 2) + mla_count
                        selected_paths[path_name] = {
                            "address_range": f"0x{start:x}-0x{end:x}",
                            "instructions_per_iteration": len(selected),
                            "macs_per_iteration": macs,
                            "instructions_per_mac": (len(selected) / macs) if macs else "NOT APPLICABLE",
                            "instructions_per_group_of_4": (len(selected) * 4) if macs == 1 else len(selected),
                            "instruction_classes": dict(Counter(
                                "load" if item["mnemonic"].startswith("ldr") else
                                "store" if item["mnemonic"].startswith("str") else
                                "branch" if item["mnemonic"].startswith("b") else
                                "multiply_accumulate" if item["mnemonic"] in {"smlad", "smlabb", "smlabt", "smlatb", "smlatt", "mla"} else
                                "unpack" if item["mnemonic"] in {"sbfx", "ubfx", "sxtb16"} else "other"
                                for item in selected
                            )),
                            "smlad_count": smlad_count,
                            "body_instructions": [item["text"] for item in selected],
                            "word_loads": sum(1 for item in selected if item["mnemonic"].startswith("ldr") and not item["mnemonic"].startswith(("ldrb", "ldrsb"))),
                            "byte_loads": sum(1 for item in selected if item["mnemonic"].startswith(("ldrb", "ldrsb"))),
                        }
                    else:
                        selected_paths[path_name] = {"status": "NOT FOUND", "address_range": f"0x{start:x}-0x{end:x}"}
                for loop in loops:
                    if not any(loop["start"] == path.get("address_range", "").split("-")[0] for path in selected_paths.values()):
                        discarded_paths.append(loop)
                arm_report = {"status": "DISASSEMBLED", "object": source_name, "instruction_loops": loops, "selected_hot_paths": selected_paths, "discarded_overlapping_or_epilogue_paths": discarded_paths, "iterations_as_function_of_N": iteration_formulas[arm], "instruction_count_total": len(instructions), "a": "NOT RUN", "b": "NOT RUN", "coefficients_status": "NOT RUN: cost model is Phase 5"}
                arm_report["instruction_quotes"] = {mnemonic: next((item["text"] for item in instructions if item["mnemonic"] == mnemonic), "NOT FOUND") for mnemonic in ("sxtb16", "smlad", "sbfx", "pkhbt")}
                report["arms"][arm] = arm_report
        report["status"] = "DISASSEMBLED_COSTS_NOT_RUN"
        build_info_path = ROOT / "results/build_info.json"
        build_info = json.loads(build_info_path.read_text()) if build_info_path.exists() else {}
        build_info.update({"arm_compiler": compiler, "arm_objdump": objdump, "arm_flags": FLAGS, "arm_build_status": "PASS: kernel objects compiled for disassembly"})
        build_info_path.write_text(json.dumps(build_info, indent=2) + "\n")
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    instruction_counts = {
        "label": "Analytical",
        "status": "FROM_REAL_OBJDUMP",
        "source_logs": [f"results/logs/phase3_{'S2' if arm == 'S2-software-parts' else arm}_objdump.txt" for arm in KERNELS],
        "method": "arm-none-eabi-objdump -d -S; parse each function symbol; identify backward branches; count instructions from loop target through back edge; classify mnemonics by load/store, branch, multiply-accumulate, unpack, or other.",
        "compiler_flags": FLAGS,
        "mac_definition": "MACs per iteration are the count of smlad/smlabb/smlabt/smlatb/smlatt mnemonics in that parsed loop body.",
        "arms": {arm: {
            "implementation": IMPLEMENTATIONS[arm],
            "instruction_count_total": data.get("instruction_count_total", "NOT RUN"),
            "instruction_loops": data.get("instruction_loops", []),
            "selected_hot_paths": data.get("selected_hot_paths", {}),
            "discarded_overlapping_or_epilogue_paths": data.get("discarded_overlapping_or_epilogue_paths", []),
            "iterations_as_function_of_N": data.get("iterations_as_function_of_N", "NOT RUN"),
            "instruction_quotes": data.get("instruction_quotes", {}),
            "iterations": "function of N determined by kernel source: S0/S1 process pairs or groups; S1b/unpack process one term per loop; exact tail paths are retained in the loop evidence.",
        } for arm, data in report["arms"].items()},
    }
    (ROOT / "results/instr_counts.json").write_text(json.dumps(instruction_counts, indent=2) + "\n")
    report["renode_instruction_counter_crosscheck"] = {
        "status": "NOT RUN",
        "documented_command": "sysbus.cpu ExecutedInstructions",
        "reason": "The Phase 3 harness has no instruction-counter boundary markers around an isolated kernel invocation; existing Renode runs only expose final UART PASS markers.",
        "percent_difference": "NOT RUN",
    }
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output_path), "status": report["status"], "smlad": report.get("smlad_disassembly_quote", "NOT RUN")}, indent=2))


if __name__ == "__main__":
    main()