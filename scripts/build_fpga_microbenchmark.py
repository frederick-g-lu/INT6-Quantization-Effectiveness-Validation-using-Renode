#!/usr/bin/env python3
"""Build the Phase 4 bare-metal driver microbenchmark, not a TFLM ELF."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    compiler = shutil.which("arm-none-eabi-gcc")
    output = ROOT / "tflm_project/benchmarks/phase4_fpga_microbenchmark.elf"
    report_path = ROOT / "results/phase4_microbenchmark_build.json"
    flags = ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard", "-O2", "-ffunction-sections", "-fdata-sections", "-fno-builtin"]
    report = {"label": "Analytical", "source": "tflm_project/benchmarks/fpga_microbenchmark.c", "flags": flags}
    if compiler is None:
        report.update({"status": "NOT RUN", "reason": "arm-none-eabi-gcc is unavailable"})
    else:
        objects = [ROOT / "tflm_project/build/src/startup.o", ROOT / "tflm_project/build/firmware/obj/eos_s3_uart.o"]
        source = ROOT / "tflm_project/benchmarks/fpga_microbenchmark.c"
        object_path = output.with_suffix(".o")
        compile_command = [compiler, *flags, "-ffreestanding", "-I", str(ROOT / "tflm_project/include"), "-I", str(ROOT / "tflm_project"), "-c", str(source), "-o", str(object_path)]
        link_command = [compiler, *flags, "-nostartfiles", "-specs=nosys.specs", "-specs=nano.specs", "-T", str(ROOT / "tflm_project/ld/eos_s3_renode.ld"), "-Wl,--gc-sections", *[str(item) for item in objects], str(object_path), "-o", str(output)]
        subprocess.run(compile_command, check=True)
        subprocess.run(link_command, check=True)
        report.update({"status": "PASS", "elf": str(output.relative_to(ROOT)), "compile_command": compile_command, "link_command": link_command})
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
