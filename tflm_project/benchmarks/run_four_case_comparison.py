#!/usr/bin/env python3
"""Run and validate the four-case MobileNet CPU/FPGA comparison.

This runner intentionally refuses to classify incomplete runs as a speedup.
Firmware must emit the required markers for every case:

  BENCHMARK_CASE=<name>
  MODEL_SHA256=<hex>
  INPUT_SHA256=<hex>
  OUTPUT_SHA256=<hex>
  SETUP_CYCLES=<integer>
  TRANSFER_CYCLES=<integer>
  CONVERSION_CYCLES=<integer>
  COMPUTE_CYCLES=<integer>
  POLL_CYCLES=<integer>
  RESULT_CYCLES=<integer>
  TOTAL_CYCLES=<integer>
    FPGA_DISPATCHES=<integer>
  DONE

The runner launches Renode scripts, captures their UART log files, and writes
JSON results. It does not use host wall-clock time as EOS S3 timing.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "results_v1" / "four_case_comparison.json"
REQUIRED_MARKERS = (
    "MODEL_SHA256",
    "INPUT_SHA256",
    "OUTPUT_SHA256",
    "SETUP_CYCLES",
    "TRANSFER_CYCLES",
    "CONVERSION_CYCLES",
    "COMPUTE_CYCLES",
    "POLL_CYCLES",
    "RESULT_CYCLES",
    "TOTAL_CYCLES",
    "FPGA_DISPATCHES",
)
CASES = (
    "int8_cpu",
    "int8_fpga_cpu",
    "int6_cpu",
    "int6_fpga_cpu",
)


@dataclass(frozen=True)
class Case:
    name: str
    resc: Path
    log: Path
    uart_log: Path
    elf: Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--int8-elf", type=Path,
                        default=ROOT / "build/firmware/elf/mobilenet_v1_int8_eos_s3_renode.elf")
    parser.add_argument("--int6-elf", type=Path,
                        default=ROOT / "build/firmware/elf/mobilenet_v1_int6sim_eos_s3_renode.elf")
    parser.add_argument("--int8-fpga-elf", type=Path,
                        default=ROOT / "build/firmware/elf/mobilenet_v1_int8_fpga_eos_s3_renode.elf")
    parser.add_argument("--int6-fpga-elf", type=Path,
                        default=ROOT / "build/firmware/elf/mobilenet_v1_int6_fpga_eos_s3_renode.elf")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    parser.add_argument("--renode", default="renode")
    return parser.parse_args()


def make_cases(args: argparse.Namespace) -> list[Case]:
    resc_dir = ROOT / "mobilenet_inference"
    log_dir = args.output.parent / "four_case_logs"
    return [
        Case("int8_cpu", resc_dir / "mobilenet.resc",
               log_dir / "int8_cpu.log", Path("/tmp/sub8_int8_cpu_uart.log"), args.int8_elf),
        Case("int8_fpga_cpu", resc_dir / "mobilenet_fpga_int8.resc",
               log_dir / "int8_fpga_cpu.log", Path("/tmp/sub8_int8_fpga_cpu_uart.log"), args.int8_fpga_elf),
        Case("int6_cpu", resc_dir / "mobilenet_int6.resc",
               log_dir / "int6_cpu.log", Path("/tmp/sub8_int6_cpu_uart.log"), args.int6_elf),
        Case("int6_fpga_cpu", resc_dir / "mobilenet_fpga_int6.resc",
               log_dir / "int6_fpga_cpu.log", Path("/tmp/sub8_int6_fpga_cpu_uart.log"), args.int6_fpga_elf),
    ]


def missing_prerequisites(cases: list[Case], renode: str) -> list[str]:
    missing = []
    if shutil.which(renode) is None:
        missing.append(f"Renode executable not found: {renode}")
    for case in cases:
        if not case.resc.is_file():
            missing.append(f"missing rescue script: {case.resc}")
        if not case.elf.is_file():
            missing.append(f"missing firmware ELF for {case.name}: {case.elf}")
    return missing


def parse_log(case: Case) -> dict[str, object]:
    text = case.log.read_text(errors="replace")
    if f"BENCHMARK_CASE={case.name}" not in text:
        raise ValueError(f"{case.name}: missing BENCHMARK_CASE marker")
    if "DONE" not in text:
        raise ValueError(f"{case.name}: missing DONE marker")

    result: dict[str, object] = {"case": case.name, "classification": "Renode-measured-firmware"}
    for marker in REQUIRED_MARKERS:
        match = re.findall(rf"{marker}=([0-9a-fA-F]+|[0-9]+)", text)
        if not match:
            raise ValueError(f"{case.name}: missing {marker} marker")
        value = match[-1]
        result[marker.lower()] = int(value) if marker.endswith("CYCLES") else value
    return result


def run_case(case: Case, renode: str, timeout_seconds: float) -> dict[str, object]:
    case.log.parent.mkdir(parents=True, exist_ok=True)
    if case.log.exists():
        case.log.unlink()
    if case.uart_log.exists():
        case.uart_log.unlink()
    command = [renode, "--console", "--disable-xwt", "-P", "-1", str(case.resc)]
    with case.log.open("w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   text=True, cwd=case.resc.parent)
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    if case.uart_log.is_file():
        with case.log.open("a") as log:
            log.write("\n" + case.uart_log.read_text(errors="replace"))
    if process.returncode not in (0, -15):
        raise RuntimeError(f"{case.name}: Renode exited with {process.returncode}")
    return parse_log(case)


def validate_comparison(results: list[dict[str, object]]) -> dict[str, object]:
    by_case = {str(item["case"]): item for item in results}
    missing = sorted(set(CASES) - set(by_case))
    if missing:
        raise ValueError(f"missing cases: {', '.join(missing)}")

    model_hashes = {by_case[name]["model_sha256"] for name in CASES}
    input_hashes = {by_case[name]["input_sha256"] for name in CASES}
    if len(model_hashes) != 1 or len(input_hashes) != 1:
        raise ValueError("model or input hashes differ between cases")

    output = {"cases": results, "classification": "Renode-measured-firmware"}
    for name in CASES:
        item = by_case[name]
        total = sum(int(item[key]) for key in (
            "setup_cycles", "transfer_cycles", "conversion_cycles",
            "compute_cycles", "poll_cycles", "result_cycles"))
        if total != int(item["total_cycles"]):
            raise ValueError(f"{name}: phase cycles do not sum to TOTAL_CYCLES")
        dispatches = int(item["fpga_dispatches"])
        if name.endswith("_fpga_cpu") and dispatches < 1:
            raise ValueError(f"{name}: no FPGA dispatch was recorded")
        if name.endswith("_cpu") and not name.endswith("_fpga_cpu") and dispatches != 0:
            raise ValueError(f"{name}: CPU-only case recorded an FPGA dispatch")

    output["conclusion"] = "comparison-complete; interpret totals only after all four cases pass"
    return output


def main() -> int:
    args = parse_args()
    cases = make_cases(args)
    missing = missing_prerequisites(cases, args.renode)
    if missing:
        print("FULL_COMPARISON_NOT_RUN", file=sys.stderr)
        for item in missing:
            print(f"- {item}", file=sys.stderr)
        return 2

    results = []
    try:
        for case in cases:
            print(f"Running {case.name}...")
            results.append(run_case(case, args.renode, args.timeout_seconds))
        comparison = validate_comparison(results)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"FULL_COMPARISON_INVALID: {exc}", file=sys.stderr)
        return 3

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(comparison, indent=2) + "\n")
    print(f"FULL_COMPARISON_PASS output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
