#!/usr/bin/env python3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("S0", "S1", "S1b", "S2")


def main() -> None:
    objdump = "arm-none-eabi-objdump"
    log_dir = ROOT / "results/logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    for arm in ARMS:
        elf = ROOT / f"tflm_project/benchmarks/phase3_{arm}.elf"
        output = subprocess.run([objdump, "-d", "-S", str(elf)], check=True, capture_output=True, text=True).stdout
        (log_dir / f"phase3_{arm}_objdump.txt").write_text(output)
    print("PASS: saved real ELF disassembly for S0, S1, S1b, and S2")


if __name__ == "__main__":
    main()