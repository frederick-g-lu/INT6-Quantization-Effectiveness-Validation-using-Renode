#!/usr/bin/env python3
"""Run the bare-metal Phase 4 microbenchmark with Renode peripheral logging."""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

import pexpect

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    output_path = ROOT / "results/phase4_microbenchmark_renode.json"
    elf = ROOT / "tflm_project/benchmarks/phase4_fpga_microbenchmark.elf"
    log_path = Path("/tmp/phase4_fpga_microbenchmark_renode.log")
    uart_path = Path("/tmp/phase4_fpga_microbenchmark_uart.log")
    with tempfile.TemporaryDirectory(prefix="phase4_microbench_renode_") as directory:
        directory_path = Path(directory)
        repl = directory_path / "eos-s3-fpga.repl"
        repl.write_text((ROOT / "tflm_project/mobilenet_inference/eos-s3-fpga-dot-product.repl").read_text().replace('filename: "tflm_project/mobilenet_inference/fpga_accelerator.py"', f'filename: "{ROOT / "tflm_project/mobilenet_inference/fpga_accelerator.py"}"'))
        rescue = directory_path / "microbenchmark.resc"
        rescue.write_text("\n".join([
            'mach add "EOS"',
            f"machine LoadPlatformDescription @{repl}",
            f"sysbus LoadELF @{elf} true",
            "sysbus WriteDoubleWord 0xE000ED08 0x60000000",
            "sysbus LogPeripheralAccess fabric True",
            f' uart CreateFileBackend "{uart_path}" true'.strip(),
            'emulation RunFor "1"',
            "quit",
        ]) + "\n")
        with log_path.open("w") as log_file:
            child = pexpect.spawn("renode", ["--console", "--disable-xwt", "-P", "-1", str(rescue)], encoding="utf-8", timeout=15)
            child.logfile = log_file
            quit_reason = "script_quit"
            while True:
                result = child.expect([pexpect.EOF, r"\[ERROR\]", r"Unhandled exception", pexpect.TIMEOUT])
                if result == 0:
                    break
                quit_reason = "error" if result in (1, 2) else "timeout"
                child.sendline("quit")
                try:
                    child.expect(pexpect.EOF, timeout=5)
                except pexpect.TIMEOUT:
                    child.close(force=True)
                break
            if child.isalive():
                child.close(force=True)
    log = log_path.read_text(errors="replace")
    uart = uart_path.read_text(errors="replace") if uart_path.is_file() else ""
    accesses = len(re.findall(r"fabric.*(?:Read|Write)|Peripheral access", log, re.IGNORECASE))
    report = {
        "label": "Modeled",
        "status": "PASS" if "FPGA_MICROBENCH_DONE" in uart and accesses > 0 else "NOT RUN",
        "firmware": str(elf.relative_to(ROOT)),
        "renode_command": "sysbus LogPeripheralAccess fabric True",
        "uart_markers": {"start": "FPGA_MICROBENCH_START" in uart, "done": "FPGA_MICROBENCH_DONE" in uart},
        "renode_access_matches": accesses,
        "quit_reason": quit_reason,
        "reason": "Renode access-log format was not parsed into per-read/per-write counts." if accesses == 0 else "Per-call counters require parsing the complete Renode peripheral log.",
        "renode_log": str(log_path),
        "uart_log": str(uart_path),
    }
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()