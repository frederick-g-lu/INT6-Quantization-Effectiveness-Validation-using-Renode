#!/usr/bin/env python3
"""Cross-check disassembly loop counts against Renode ExecutedInstructions deltas."""
from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

import pexpect

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard", "-O2", "-g3", "-Wall", "-Wextra", "-ffunction-sections", "-fdata-sections", "-std=c11"]
ARMS = {
    "S0": ("dot_i8", "dot_i8", "signed"),
    "S1": ("dot_i6", "dot_i6", "packed"),
    "S1_pkhbt": ("dot_i6_pkhbt", "dot_i6_pkhbt", "packed"),
    "S1b": ("dot_i6_naive", "dot_i6_naive", "packed"),
    "unpack": ("unpack_i6_to_i8", "unpack_i6_to_i8", "unpack"),
}
REPEATS = (10, 110)
LENGTHS = (4, 40)


def emit_source(arm: str, function: str, data_kind: str, count: int, repeats: int, path: Path) -> None:
    signed = [1 + index % 4 for index in range(count)]
    packed_codes = signed if data_kind == "signed" else [1 + index % 4 for index in range(count)]
    packed_bytes = []
    for index in range(0, count, 4):
        word = sum(code << (lane * 6) for lane, code in enumerate(packed_codes[index:index + 4]))
        packed_bytes.extend(word.to_bytes(3, "little"))
    lines = ["#include <stdint.h>", '#include "eos_s3_uart.h"', '#include "benchmarks/kernels/kernel_api.h"', "volatile int32_t sink;", "volatile int8_t output[64];"]
    lines.append(f"static const int8_t signed_weights[{count}] = {{{','.join(str(value) for value in signed)}}};")
    lines.append(f"static const uint8_t packed_weights[{len(packed_bytes)}] = {{{','.join(str(value) for value in packed_bytes)}}};")
    lines.append(f"static const int8_t activations[{count}] = {{{','.join(str(value) for value in signed)}}};")
    lines.append("int main(void) {")
    lines.append(f"  for (uint32_t repeat = 0; repeat < {repeats}; ++repeat) {{")
    if data_kind == "signed":
        lines.append(f"    sink += {function}(signed_weights, activations, {count});")
    elif data_kind == "packed":
        lines.append(f"    sink += {function}(packed_weights, activations, {count});")
    else:
        lines.append(f"    {function}(packed_weights, output, {count});")
    lines.append("  }")
    lines.append("  eos_s3_uart_init();")
    lines.append(f'  eos_s3_uart_puts("COUNTER_{arm}_N{count}_R{repeats}_DONE\\n");')
    lines.append("  while (1) {}")
    lines.append("}")
    path.write_text("\n".join(lines) + "\n")


def build_elf(arm: str, function: str, data_kind: str, count: int, repeats: int, directory: Path) -> Path:
    source = directory / f"counter_{arm}_N{count}_R{repeats}.c"
    obj = directory / f"counter_{arm}_N{count}_R{repeats}.o"
    elf = directory / f"counter_{arm}_N{count}_R{repeats}.elf"
    emit_source(arm, function, data_kind, count, repeats, source)
    compiler = "arm-none-eabi-gcc"
    subprocess.run([compiler, *FLAGS, "-ffreestanding", "-I", str(ROOT / "tflm_project/include"), "-I", str(ROOT / "tflm_project"), "-I", str(ROOT / "tflm_project/benchmarks/kernels"), "-c", str(source), "-o", str(obj)], check=True)
    subprocess.run([compiler, *FLAGS, "-nostartfiles", "-specs=nosys.specs", "-specs=nano.specs", "-T", str(ROOT / "tflm_project/ld/eos_s3_renode.ld"), "-Wl,--gc-sections", str(ROOT / "tflm_project/build/src/startup.o"), str(ROOT / "tflm_project/build/firmware/obj/eos_s3_uart.o"), str(obj), str(ROOT / f"tflm_project/benchmarks/kernels/{function}.c"), "-o", str(elf)], check=True)
    return elf


def run_renode(arm: str, count: int, repeats: int, elf: Path, directory: Path) -> dict:
    uart = Path(f"/tmp/phase3_counter_{arm}_N{count}_R{repeats}.log")
    uart.unlink(missing_ok=True)
    log_path = ROOT / "results/logs" / f"phase3_counter_{arm}_N{count}_R{repeats}.log"
    repl = directory / f"counter_{arm}_N{count}_R{repeats}.repl"
    repl.write_text((ROOT / "tflm_project/mobilenet_inference/eos-s3-fpga-dot-product.repl").read_text().replace('filename: "tflm_project/mobilenet_inference/fpga_accelerator.py"', f'filename: "{ROOT / "tflm_project/mobilenet_inference/fpga_accelerator.py"}"'))
    resc = directory / f"counter_{arm}_N{count}_R{repeats}.resc"
    resc.write_text("\n".join(["mach add \"EOS\"", f"machine LoadPlatformDescription @{repl}", f"sysbus LoadELF @{elf} true", "sysbus WriteDoubleWord 0xE000ED08 0x60000000", f' uart CreateFileBackend "{uart}" true', "start"]) + "\n")
    with log_path.open("w") as log:
        child = pexpect.spawn("renode", ["--console", "--disable-xwt", "-P", "-1", str(resc)], encoding="utf-8", timeout=1)
        child.logfile = log
        marker = f"COUNTER_{arm}_N{count}_R{repeats}_DONE"
        value = None
        deadline = 40
        for _ in range(deadline * 2):
            if uart.is_file() and marker in uart.read_text(errors="replace"):
                child.sendline("sysbus.cpu ExecutedInstructions")
                try:
                    child.expect(r"0x[0-9a-fA-F]{16}", timeout=3)
                    value = int(child.match.group(0).strip(), 0)
                    child.expect(r"\(EOS\)", timeout=3)
                except pexpect.TIMEOUT:
                    pass
                child.sendline("quit")
                break
            try:
                child.expect([r"Unhandled exception", r"Could not find file", r"ERROR", pexpect.EOF], timeout=0.5)
                if child.match and child.match.group(0):
                    break
            except pexpect.TIMEOUT:
                pass
        try:
            child.expect(pexpect.EOF, timeout=5)
        except pexpect.TIMEOUT:
            child.terminate(force=True)
    return {"arm": arm, "N": count, "repeats": repeats, "elf": str(elf), "marker": marker, "executed_instructions": value, "log": str(log_path.relative_to(ROOT)), "counter_command": "sysbus.cpu ExecutedInstructions"}


def main() -> None:
    instr = json.loads((ROOT / "results/instr_counts.json").read_text())
    expected = {
        "S0": instr["arms"]["S0"]["instruction_loops"][0]["instruction_count"] * 2,
        "S1": instr["arms"]["S1"]["instruction_loops"][1]["instruction_count"],
        "S1_pkhbt": instr["arms"]["S1_pkhbt"]["instruction_loops"][0]["instruction_count"],
        "S1b": instr["arms"]["S1b"]["instruction_loops"][0]["instruction_count"] * 4,
        "unpack": instr["arms"]["S2-software-parts"]["instruction_loops"][0]["instruction_count"] * 4,
    }
    runs = []
    with tempfile.TemporaryDirectory(prefix="phase3_counter_build_") as directory_name:
        directory = Path(directory_name)
        for arm, (function, _, kind) in ARMS.items():
            for count in LENGTHS:
                for repeats in REPEATS:
                    elf = build_elf(arm, function, kind, count, repeats, directory)
                    runs.append(run_renode(arm, count, repeats, elf, directory))
    comparisons = {}
    for arm in ARMS:
        by_n = {}
        for count in LENGTHS:
            values = [r for r in runs if r["arm"] == arm and r["N"] == count]
            c1 = next(r["executed_instructions"] for r in values if r["repeats"] == 10)
            c2 = next(r["executed_instructions"] for r in values if r["repeats"] == 110)
            by_n[str(count)] = {"c_R1": c1, "c_R2": c2, "per_call": None if c1 is None or c2 is None else (c2 - c1) / 100}
        if any(item["per_call"] is None for item in by_n.values()):
            comparisons[arm] = {"status": "NOT RUN", "runs": by_n, "per_group": "NOT RUN", "percentage_difference": "NOT RUN"}
            continue
        groups_delta = math.ceil(40 / 4) - math.ceil(4 / 4)
        per_group = (by_n["40"]["per_call"] - by_n["4"]["per_call"]) / groups_delta
        difference = abs(per_group - expected[arm]) / expected[arm] * 100
        comparisons[arm] = {"status": "PASS" if difference <= 5 else "UNRESOLVED_OVER_5_PERCENT", "runs": by_n, "expected_disassembly_instructions_per_group": expected[arm], "measured_instructions_per_group": per_group, "percentage_difference": difference}
    report = {"label": "Modeled", "status": "PASS" if all(item["status"] == "PASS" for item in comparisons.values()) else "UNRESOLVED", "counter_command": "sysbus.cpu ExecutedInstructions", "interpretation": "instruction counts, not cycles", "comparisons": comparisons, "raw_runs": runs}
    output = ROOT / "results/phase3_instruction_counter_crosscheck.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": report["status"], "comparisons": comparisons}, indent=2))


if __name__ == "__main__":
    main()
