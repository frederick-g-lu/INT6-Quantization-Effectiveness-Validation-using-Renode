#!/usr/bin/env python3
"""Compare matched Cortex-A9 INT8 and CPU-driven INT6 Renode instruction counts."""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

import pexpect

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x43C00000
WEIGHTS = 0x10000000
ACTIVATIONS = 0x10001000
READY_MAGIC = 0x52445931
GO_MAGIC = 0x474F3031
DONE_MAGIC = 0x444F4E31
DEFAULT_SHAPES = (9, 27, 512, 1024)
REPEATS = 3

FIRMWARE = r"""
#include <stdint.h>

#define K @TERMS@
#define GROUPS ((K + 3) / 4)
#define BASE 0x43C00000u
#define WEIGHTS 0x10000000u
#define ACTIVATIONS 0x10001000u
#define READY_MAGIC 0x52445931u
#define GO_MAGIC 0x474F3031u
#define DONE_MAGIC 0x444F4E31u

volatile uint32_t bench_ready;
volatile uint32_t bench_go;
volatile uint32_t bench_done;
volatile int32_t bench_output;
static volatile int8_t weights[K];
static volatile int8_t activations[K];
static volatile uint8_t packed[GROUPS * 3];

static int32_t cpu_i8(void) {
    int32_t accumulator = 0;
    for (uint32_t i = 0; i < K; ++i) {
        accumulator += (int32_t)weights[i] * (int32_t)activations[i];
    }
    return accumulator;
}

static int32_t cpu_plus_fpga_i6(void) {
    volatile uint32_t *registers = (volatile uint32_t *)BASE;
    for (uint32_t group = 0; group < GROUPS; ++group) {
        uint32_t word = 0;
        for (uint32_t lane = 0; lane < 4; ++lane) {
            uint32_t index = group * 4 + lane;
            uint32_t code = index < K ? ((uint8_t)weights[index] & 0x3Fu) : 0;
            word |= code << (lane * 6);
        }
        packed[group * 3] = (uint8_t)word;
        packed[group * 3 + 1] = (uint8_t)(word >> 8);
        packed[group * 3 + 2] = (uint8_t)(word >> 16);
    }
    for (uint32_t i = 0; i < GROUPS * 3; ++i) {
        ((volatile uint8_t *)WEIGHTS)[i] = packed[i];
    }
    for (uint32_t i = 0; i < K; ++i) {
        ((volatile uint8_t *)ACTIVATIONS)[i] = (uint8_t)activations[i];
    }

    registers[1] = 3;
    registers[8] = WEIGHTS;
    registers[9] = ACTIVATIONS;
    registers[10] = GROUPS;
    registers[11] = 0;
    registers[0] = 1;
    while (registers[6] != 2) {
    }
    return (int32_t)registers[12];
}

__attribute__((noinline)) int32_t benchmark_region(void) {
#ifdef FPGA_W6
    return cpu_plus_fpga_i6();
#else
    return cpu_i8();
#endif
}

__attribute__((noinline)) void benchmark_end_marker(void) {
    __asm volatile("" ::: "memory");
}

int main(void) {
    for (uint32_t i = 0; i < K; ++i) {
        weights[i] = (int8_t)((int32_t)(i % 13) - 6);
        activations[i] = (int8_t)((int32_t)(i % 7) - 3);
    }
    bench_ready = READY_MAGIC;
    while (bench_go != GO_MAGIC) {
    }
    bench_output = benchmark_region();
    benchmark_end_marker();
    bench_done = DONE_MAGIC;
    for (;;) {
        __asm volatile("wfi");
    }
}
"""

STARTUP = r"""
.syntax unified
.cpu cortex-a9
.arm
.global _start
_start:
    ldr sp, =0x3FF00000
    bl main
1:
    b 1b
"""

LINKER = r"""
ENTRY(_start)
PHDRS
{
    text PT_LOAD FLAGS(5);
    data PT_LOAD FLAGS(6);
}
SECTIONS
{
    . = 0x00100000;
    .text : { *(.text*) *(.ARM.extab*) *(.ARM.exidx*) } :text
    .rodata : { *(.rodata*) } :text
    .data : { *(.data*) } :data
    .bss : { *(.bss*) *(COMMON) } :data
}
"""


def build_firmware(terms: int, fpga: bool, directory: Path) -> tuple[Path, dict[str, int]]:
    source = directory / f"benchmark_{terms}_{'fpga' if fpga else 'cpu'}.c"
    startup = directory / "startup.S"
    linker = directory / "zynq.ld"
    elf = directory / f"benchmark_{terms}_{'fpga' if fpga else 'cpu'}.elf"
    source.write_text(FIRMWARE.replace("@TERMS@", str(terms)))
    startup.write_text(STARTUP)
    linker.write_text(LINKER)
    command = [
        "arm-none-eabi-gcc",
        "-mcpu=cortex-a9",
        "-marm",
        "-O2",
        "-g",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables",
        "-nostdlib",
        "-Wl,--build-id=none",
        "-T",
        str(linker),
    ]
    if fpga:
        command.insert(1, "-DFPGA_W6")
    subprocess.run([*command, str(startup), str(source), "-o", str(elf)], check=True)
    symbols_text = subprocess.run(
        ["arm-none-eabi-nm", "-n", str(elf)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    symbols = {
        name: int(address, 16)
        for address, _, name in (line.split(maxsplit=2) for line in symbols_text.splitlines() if line.strip())
        if name in {"bench_ready", "bench_go", "bench_done", "bench_output", "benchmark_region", "benchmark_end_marker"}
    }
    if set(symbols) != {"bench_ready", "bench_go", "bench_done", "bench_output", "benchmark_region", "benchmark_end_marker"}:
        raise RuntimeError(f"Missing benchmark control symbols in {elf}: {symbols}")
    return elf, symbols


def expected_output(terms: int) -> int:
    return sum(((i % 13) - 6) * ((i % 7) - 3) for i in range(terms))


def read_monitor_value(child: pexpect.spawn, command: str, digits: int) -> int:
    child.sendline(command)
    child.expect(re.compile(rf"(?m)^\s*0x([0-9a-fA-F]{{{digits}}})\s*$"))
    value = int(child.match.group(1), 16)
    child.expect(r"\(ZedBoard\)")
    return value


def run_one(terms: int, fpga: bool, repeat: int, elf: Path, symbols: dict[str, int], directory: Path) -> dict:
    repl = directory / f"zedboard_{terms}_{int(fpga)}_{repeat}.repl"
    rescue = directory / f"zedboard_{terms}_{int(fpga)}_{repeat}.resc"
    repl.write_text(
        'using "/opt/renode/platforms/boards/zedboard.repl"\n\n'
        f"fabric: Python.PythonPeripheral @ sysbus 0x{BASE:08x}\n"
        "    size: 0x20000\n"
        "    initable: true\n"
        f'    filename: "{ROOT / "tflm_project/mobilenet_inference/fpga_accelerator.py"}"\n'
    )
    hooks = directory / f"hooks_{terms}_{int(fpga)}_{repeat}.py"
    hooks.write_text(
        "cpu = monitor.Machine['sysbus.cpu']\n"
        "def pause_at_hook(cpu, addr):\n"
        "    cpu.InfoLog('benchmark hook reached at 0x{0:X}', addr)\n"
        "    cpu.RemoveHooksAt(addr)\n"
        "    cpu.Pause()\n"
        f"cpu.AddHook(0x{symbols['benchmark_region']:08x}, pause_at_hook)\n"
        f"cpu.AddHook(0x{symbols['benchmark_end_marker']:08x}, pause_at_hook)\n"
        "cpu.ActivateNewHooks()\n"
        "cpu.InfoLog('benchmark hooks registered')\n"
    )
    rescue.write_text(
        "\n".join(
            [
                'mach create "ZedBoard"',
                f"machine LoadPlatformDescription @{repl}",
                f"sysbus LoadELF @{elf} true",
                f"include @{hooks}",
                "start",
            ]
        )
        + "\n"
    )
    log_path = directory / f"zynq_benchmark_{terms}_{int(fpga)}_{repeat}.log"
    child = pexpect.spawn(
        "renode",
        ["--console", "--disable-xwt", "-P", "-1", str(rescue)],
        encoding="utf-8",
        timeout=10,
    )
    log_file = log_path.open("w")
    try:
        child.logfile = log_file
        child.expect(r"Machine started\.")

        def read_word(address: int, expected: int | None = None, timeout: int = 10) -> int:
            child.sendline(f"sysbus ReadDoubleWord 0x{address:08x}")
            if expected is not None:
                patterns = [
                    re.compile(rf"0x{expected:08x}", re.IGNORECASE),
                    re.compile(r"0x00000000", re.IGNORECASE),
                ]
                result = child.expect(patterns, timeout=timeout)
                return expected if result == 0 else 0
            child.expect(r"0x[0-9a-fA-F]{16}", timeout=timeout)
            return int(child.match.group(0), 16)

        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            ready = read_word(symbols["bench_ready"], READY_MAGIC)
            if ready == READY_MAGIC:
                break
            time.sleep(0.005)
        else:
            raise TimeoutError(f"Firmware did not signal ready (K={terms}, FPGA={fpga})")

        child.sendline("pause")
        child.expect(r"Machine paused\.")
        child.sendline(f"sysbus WriteDoubleWord 0x{symbols['bench_go']:08x} 0x{GO_MAGIC:08x}")
        child.sendline("start")
        child.expect(r"Machine resumed\.")
        child.expect(
            rf"benchmark hook reached at 0x{symbols['benchmark_region']:X}",
            timeout=30,
        )
        baseline = read_monitor_value(child, "sysbus.cpu GetCurrentInstructionsCount", 16)
        child.sendline("sysbus.cpu Resume")
        child.expect(
            rf"benchmark hook reached at 0x{symbols['benchmark_end_marker']:X}",
            timeout=30,
        )
        final = read_monitor_value(child, "sysbus.cpu GetCurrentInstructionsCount", 16)
        expected = expected_output(terms) & 0xFFFFFFFF
        output = read_monitor_value(
            child, f"sysbus ReadDoubleWord 0x{symbols['bench_output']:08x}", 8
        )
    finally:
        if child.isalive():
            try:
                child.sendline("quit")
                child.expect(pexpect.EOF, timeout=5)
            except (pexpect.TIMEOUT, pexpect.EOF):
                child.close(force=True)
        log_file.close()
    expected = expected_output(terms) & 0xFFFFFFFF
    if output != expected:
        raise AssertionError(
            f"Wrong output for K={terms}, FPGA={fpga}: got 0x{output:08x}, expected 0x{expected:08x}"
        )
    if final <= baseline:
        raise AssertionError(f"Non-positive instruction delta for K={terms}, FPGA={fpga}")
    return {
        "K": terms,
        "implementation": "CPU_INT8" if not fpga else "CPU_plus_PythonPeripheral_INT6",
        "repeat": repeat,
        "executed_instruction_delta": final - baseline,
        "output_int32": output if output < 0x80000000 else output - 0x100000000,
        "output_matches_reference": True,
        "counter": "sysbus.cpu GetCurrentInstructionsCount",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shapes", type=int, nargs="+", default=list(DEFAULT_SHAPES))
    parser.add_argument("--repeats", type=int, default=REPEATS)
    args = parser.parse_args()
    if args.repeats < 1 or any(terms < 1 or terms > 1024 for terms in args.shapes):
        parser.error("repeats must be positive and each shape must be in [1, 1024]")

    raw_runs = []
    with tempfile.TemporaryDirectory(prefix="zynq_instruction_benchmark_") as build_dir:
        directory = Path(build_dir)
        for terms in args.shapes:
            for fpga in (False, True):
                elf, symbols = build_firmware(terms, fpga, directory)
                for repeat in range(1, args.repeats + 1):
                    raw_runs.append(run_one(terms, fpga, repeat, elf, symbols, directory))

    results = []
    for terms in args.shapes:
        pair = {"K": terms}
        for implementation in ("CPU_INT8", "CPU_plus_PythonPeripheral_INT6"):
            counts = [
                run["executed_instruction_delta"]
                for run in raw_runs
                if run["K"] == terms and run["implementation"] == implementation
            ]
            pair[implementation] = {
                "repeats": len(counts),
                "instruction_counts": counts,
                "median": statistics.median(counts),
                "min": min(counts),
                "max": max(counts),
            }
        pair["outputs_match"] = all(
            run["output_matches_reference"] for run in raw_runs if run["K"] == terms
        ) and len(
            {
                run["output_int32"]
                for run in raw_runs
                if run["K"] == terms
            }
        ) == 1
        if not pair["outputs_match"]:
            raise AssertionError(f"CPU and INT6 output mismatch at K={terms}")
        results.append(pair)

    version_process = subprocess.run(
        ["renode", "--version"], check=True, capture_output=True, text=True
    )
    version_output = version_process.stdout + version_process.stderr
    report = {
        "label": "Renode modeled instruction counts; not cycles, virtual-time latency, or hardware measurements",
        "status": "PASS",
        "renode_version": next(
            (line.strip() for line in version_output.splitlines() if line.startswith("Renode v")),
            "UNKNOWN",
        ),
        "platform": "ZedBoard/Zynq-7000, ARMv7-A Cortex-A9",
        "method": "A scalar C benchmark (not a full inference or optimized NEON kernel) prepares identical synthetic signed int8 values before the ready marker. CPU hooks pause exactly at benchmark_region entry and benchmark_end_marker after the output store; the delta is read while the CPU is paused at those boundaries with sysbus.cpu GetCurrentInstructionsCount. CPU_INT8 performs a software dot product; CPU_plus_PythonPeripheral_INT6 packs signed W6 weights, copies packed weights and A8 activations through the modeled system bus, and issues the peripheral command. The vectors do not exercise affine zero points, requantization, or full-network control flow.",
        "peripheral_compute": "PythonPeripheral computation is synchronous with no modeled service delay; its Python work is not included in the CPU ExecutedInstructions counter.",
        "timing_interpretation": "Renode instruction counts are not Cortex-A9 cycle counts or inference latency. This comparison cannot establish that INT6 is faster.",
        "compiler_flags": ["-mcpu=cortex-a9", "-marm", "-O2", "-ffreestanding", "-fno-builtin"],
        "source_references": [
            "scripts/benchmark_zynq_instruction_counts.py",
            "tflm_project/mobilenet_inference/fpga_accelerator.py",
            "results/zynq_renode.json",
            "results/cross_board_transfer_measurements.json",
        ],
        "results": results,
        "raw_runs": raw_runs,
    }
    output = ROOT / "results/zynq_cpu_fpga_instruction_counts.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
