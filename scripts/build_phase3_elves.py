#!/usr/bin/env python3
"""Build one bare-metal ELF per Phase 3 kernel and generate UART golden checks."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL_DIR = ROOT / "tflm_project/benchmarks/kernels"
OUT_DIR = ROOT / "tflm_project/benchmarks"
FLAGS = ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard", "-O2", "-g3", "-Wall", "-Wextra", "-ffunction-sections", "-fdata-sections", "-std=c11"]
ARMS = {"S0": "dot_i8", "S1": "dot_i6_pkhbt", "S1b": "dot_i6_naive", "S2": "unpack_i6_to_i8"}


def build_intrinsic_test(compiler: str, startup: Path, uart: Path) -> str:
    source = ROOT / "tflm_project/benchmarks/intrinsic_known_answer.c"
    object_path = OUT_DIR / "intrinsic_known_answer.o"
    elf = OUT_DIR / "intrinsic_known_answer.elf"
    subprocess.run([compiler, *FLAGS, "-ffreestanding", "-I", str(ROOT / "tflm_project/include"), "-I", str(ROOT / "tflm_project"), "-c", str(source), "-o", str(object_path)], check=True)
    subprocess.run([compiler, *FLAGS, "-nostartfiles", "-specs=nosys.specs", "-specs=nano.specs", "-T", str(ROOT / "tflm_project/ld/eos_s3_renode.ld"), "-Wl,--gc-sections", str(startup), str(uart), str(object_path), "-o", str(elf)], check=True)
    return str(elf)


def emit_harness(arm: str, function: str, vectors: list[dict], path: Path) -> None:
    lines = ["#include <stdint.h>", '#include "eos_s3_uart.h"', '#include "kernels/kernel_api.h"', ""]
    for index, vector in enumerate(vectors):
        weights = vector["weights_raw_int6"]
        activations = vector["activations_int8"]
        packed_bytes = bytearray()
        for i in range(0, len(weights), 4):
            packed_bytes.extend(sum(code << (lane * 6) for lane, code in enumerate(weights[i:i + 4])).to_bytes(3, "little"))
        packed = list(packed_bytes)
        packed.append(0)
        lines.append(f"static const uint8_t w{index}[] = {{{','.join(str(value) for value in packed)}}};")
        lines.append(f"static const int8_t a{index}[] __attribute__((aligned(4))) = {{{','.join(str(value) for value in activations)}}};")
        signed = [code - 64 if code & 0x20 else code for code in weights]
        lines.append(f"static const int8_t s{index}[] __attribute__((aligned(4))) = {{{','.join(str(value) for value in signed)}}};")
        lines.append(f"static const int32_t e{index} = {vector['expected_acc_int32']};")
    lines.append("int main(void) {")
    lines.append("  uint32_t pass = 1; eos_s3_uart_init();")
    for index, vector in enumerate(vectors):
        count = len(vector["weights_raw_int6"])
        if arm == "S2":
            lines.append(f"  int8_t out{index}[{count}]; unpack_i6_to_i8(w{index}, out{index}, {count});")
            lines.append(f"  for (uint32_t j=0; j<{count}; ++j) if (out{index}[j] != s{index}[j]) pass=0;")
        elif arm == "S0":
            lines.append(f"  if (dot_i8(s{index}, a{index}, {count}) != e{index}) pass=0;")
        else:
            lines.append(f"  if ({function}(w{index}, a{index}, {count}) != e{index}) pass=0;")
    lines.append(f'  eos_s3_uart_puts(pass ? "PHASE3_{arm}_PASS\\n" : "PHASE3_{arm}_FAIL\\n"); while (1) {{}}')
    lines.append("}")
    path.write_text("\n".join(lines) + "\n")


def main() -> None:
    compiler = "arm-none-eabi-gcc"
    golden = json.loads((ROOT / "results/golden_vectors.json").read_text())["vectors"]
    startup = ROOT / "tflm_project/build/src/startup.o"
    uart = ROOT / "tflm_project/build/firmware/obj/eos_s3_uart.o"
    for arm, function in ARMS.items():
        source = OUT_DIR / f"phase3_{arm}_harness.c"
        object_path = OUT_DIR / f"phase3_{arm}_harness.o"
        elf = OUT_DIR / f"phase3_{arm}.elf"
        emit_harness(arm, function, golden, source)
        subprocess.run([compiler, *FLAGS, "-ffreestanding", "-I", str(ROOT / "tflm_project/include"), "-I", str(ROOT / "tflm_project"), "-I", str(KERNEL_DIR), "-c", str(source), "-o", str(object_path)], check=True)
        subprocess.run([compiler, *FLAGS, "-nostartfiles", "-specs=nosys.specs", "-specs=nano.specs", "-T", str(ROOT / "tflm_project/ld/eos_s3_renode.ld"), "-Wl,--gc-sections", str(startup), str(uart), str(object_path), str(KERNEL_DIR / f"{function}.c"), "-o", str(elf)], check=True)
    intrinsic_elf = build_intrinsic_test(compiler, startup, uart)
    build_info_path = ROOT / "results/build_info.json"
    build_info = json.loads(build_info_path.read_text()) if build_info_path.exists() else {}
    build_info.update({"arm_compiler": compiler, "arm_objdump": "arm-none-eabi-objdump", "arm_size": "arm-none-eabi-size", "arm_flags": FLAGS, "arm_build_status": "PASS: standalone Phase 3 ELFs built"})
    build_info_path.write_text(json.dumps(build_info, indent=2) + "\n")
    print(json.dumps({"status": "PASS", "elves": [str(OUT_DIR / f"phase3_{arm}.elf") for arm in ARMS], "intrinsic_elf": intrinsic_elf, "build_info": str(build_info_path)}, indent=2))


if __name__ == "__main__":
    main()
