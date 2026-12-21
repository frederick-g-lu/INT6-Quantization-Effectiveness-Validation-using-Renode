#!/usr/bin/env python3
"""Compare software W6A8 with a modeled Zynq W6A8 accelerator path."""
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
GLOBAL_TIMER_LOW = 0xF8F00200
GLOBAL_TIMER_CONTROL = 0xF8F00208
GLOBAL_TIMER_HZ = 433_333_333
CPU_TO_FPGA_MBPS = 33.193697406453609
FPGA_TO_CPU_MBPS = 40.213786138420517
DEFAULT_SHAPES = (9, 27, 512, 1024)
DEFAULT_REPEATS = 3
PL_CLOCKS_HZ = (50_000_000, 100_000_000, 150_000_000)
PL_CYCLES_PER_GROUP = (1, 2, 4)
WEIGHT_RESIDENCY_INFERENCES = (1, 10, 100, 1000)

FIRMWARE = r"""
#include <stdint.h>

#define K @TERMS@
#define GROUPS ((K + 3) / 4)
#define BASE 0x43C00000u
#define WEIGHTS 0x10000000u
#define ACTIVATIONS 0x10001000u
#define GLOBAL_TIMER_CONTROL 0xF8F00208u
#define READY_MAGIC 0x52445931u
#define GO_MAGIC 0x474F3031u
#define DONE_MAGIC 0x444F4E31u

volatile uint32_t bench_ready;
volatile uint32_t bench_go;
volatile uint32_t bench_done;
volatile int32_t bench_output;

static void prepare_data(void) {
    volatile uint8_t *packed = (volatile uint8_t *)WEIGHTS;
    volatile uint8_t *activations = (volatile uint8_t *)ACTIVATIONS;
    for (uint32_t group = 0; group < GROUPS; ++group) {
        uint32_t word = 0;
        for (uint32_t lane = 0; lane < 4; ++lane) {
            uint32_t index = group * 4 + lane;
            int32_t weight = index < K ? (int32_t)(index % 13) - 6 : 0;
            int32_t activation = index < K ? (int32_t)(index % 7) - 3 : 0;
            word |= ((uint32_t)weight & 0x3Fu) << (lane * 6);
            activations[index] = (uint8_t)activation;
        }
        packed[group * 3] = (uint8_t)word;
        packed[group * 3 + 1] = (uint8_t)(word >> 8);
        packed[group * 3 + 2] = (uint8_t)(word >> 16);
    }
}

static int32_t cpu_w6(void) {
    volatile uint8_t *packed = (volatile uint8_t *)WEIGHTS;
    volatile uint8_t *activations = (volatile uint8_t *)ACTIVATIONS;
    int32_t accumulator = 0;
    for (uint32_t group = 0; group < GROUPS; ++group) {
        uint32_t word = (uint32_t)packed[group * 3]
            | ((uint32_t)packed[group * 3 + 1] << 8)
            | ((uint32_t)packed[group * 3 + 2] << 16);
        for (uint32_t lane = 0; lane < 4; ++lane) {
            uint32_t code = (word >> (lane * 6)) & 0x3Fu;
            int32_t weight = (code & 0x20u) ? (int32_t)code - 64 : (int32_t)code;
            int32_t activation = (int8_t)activations[group * 4 + lane];
            accumulator += weight * activation;
        }
    }
    return accumulator;
}

static int32_t fpga_w6(void) {
    volatile uint32_t *registers = (volatile uint32_t *)BASE;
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
    return fpga_w6();
#else
    return cpu_w6();
#endif
}

__attribute__((noinline)) void benchmark_end_marker(void) {
    __asm volatile("" ::: "memory");
}

int main(void) {
    *(volatile uint32_t *)GLOBAL_TIMER_CONTROL = 1u;
    prepare_data();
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


def expected_output(terms: int) -> int:
    return sum(((index % 13) - 6) * ((index % 7) - 3) for index in range(terms))


def groups_for(terms: int) -> int:
    return (terms + 3) // 4


def read_monitor_value(child: pexpect.spawn, command: str, digits: int) -> int:
    child.sendline(command)
    child.expect(re.compile(rf"(?m)^\s*0x([0-9a-fA-F]{{{digits}}})\s*$"))
    match = child.match
    if not isinstance(match, re.Match):
        raise RuntimeError(f"Monitor returned no value for command: {command}")
    value = int(match.group(1), 16)
    child.expect(r"\(ZedBoard\)")
    return value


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
    required = {
        "bench_ready",
        "bench_go",
        "bench_done",
        "bench_output",
        "benchmark_region",
        "benchmark_end_marker",
    }
    symbols = {
        name: int(address, 16)
        for address, _, name in (line.split(maxsplit=2) for line in symbols_text.splitlines() if line.strip())
        if name in required
    }
    if set(symbols) != required:
        raise RuntimeError(f"Missing benchmark control symbols in {elf}: {symbols}")
    return elf, symbols


def run_one(
    terms: int,
    fpga: bool,
    repeat: int,
    elf: Path,
    symbols: dict[str, int],
    directory: Path,
) -> dict:
    tag = f"{terms}_{int(fpga)}_{repeat}"
    repl = directory / f"zedboard_{tag}.repl"
    rescue = directory / f"zedboard_{tag}.resc"
    repl.write_text(
        'using "/opt/renode/platforms/boards/zedboard.repl"\n\n'
        f"fabric: Python.PythonPeripheral @ sysbus 0x{BASE:08x}\n"
        "    size: 0x20000\n"
        "    initable: true\n"
        f'    filename: "{ROOT / "tflm_project/mobilenet_inference/fpga_accelerator.py"}"\n'
    )
    hooks = directory / f"hooks_{tag}.py"
    hooks.write_text(
        "cpu = monitor.Machine['sysbus.cpu']\n"
        "def pause_at_hook(cpu, addr):\n"
        "    cpu.InfoLog('benchmark hook reached at 0x{0:X}', addr)\n"
        "    cpu.RemoveHooksAt(addr)\n"
        "    cpu.Pause()\n"
        f"cpu.AddHook(0x{symbols['benchmark_region']:08x}, pause_at_hook)\n"
        f"cpu.AddHook(0x{symbols['benchmark_end_marker']:08x}, pause_at_hook)\n"
        "cpu.ActivateNewHooks()\n"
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
    log_path = directory / f"zynq_w6_{tag}.log"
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

        def read_word(address: int, expected: int, timeout: int = 10) -> int:
            child.sendline(f"sysbus ReadDoubleWord 0x{address:08x}")
            result = child.expect(
                [
                    re.compile(rf"0x{expected:08x}", re.IGNORECASE),
                    re.compile(r"0x00000000", re.IGNORECASE),
                ],
                timeout=timeout,
            )
            child.expect(r"\(ZedBoard\)")
            return expected if result == 0 else 0

        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if read_word(symbols["bench_ready"], 0x52445931) == 0x52445931:
                break
            time.sleep(0.005)
        else:
            raise TimeoutError(f"Firmware did not signal ready (K={terms}, FPGA={fpga})")

        child.sendline("pause")
        child.expect(r"Machine paused\.")
        child.sendline(
            f"sysbus WriteDoubleWord 0x{symbols['bench_go']:08x} 0x474F3031"
        )
        child.sendline("start")
        child.expect(r"Machine resumed\.")
        child.expect(
            rf"benchmark hook reached at 0x{symbols['benchmark_region']:X}",
            timeout=30,
        )
        start_instructions = read_monitor_value(
            child, "sysbus.cpu GetCurrentInstructionsCount", 16
        )
        start_ticks = read_monitor_value(
            child, f"sysbus ReadDoubleWord 0x{GLOBAL_TIMER_LOW:08x}", 8
        )
        child.sendline("sysbus.cpu Resume")
        child.expect(
            rf"benchmark hook reached at 0x{symbols['benchmark_end_marker']:X}",
            timeout=30,
        )
        end_instructions = read_monitor_value(
            child, "sysbus.cpu GetCurrentInstructionsCount", 16
        )
        end_ticks = read_monitor_value(
            child, f"sysbus ReadDoubleWord 0x{GLOBAL_TIMER_LOW:08x}", 8
        )
        output = read_monitor_value(
            child, f"sysbus ReadDoubleWord 0x{symbols['bench_output']:08x}", 8
        )
        peripheral_read_count = read_monitor_value(
            child, f"sysbus ReadDoubleWord 0x{BASE + 0x34:08x}", 8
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
    instruction_delta = end_instructions - start_instructions
    timer_delta = (end_ticks - start_ticks) & 0xFFFFFFFF
    if instruction_delta <= 0 or timer_delta <= 0:
        raise AssertionError(
            f"Non-positive measurement for K={terms}, FPGA={fpga}: "
            f"instructions={instruction_delta}, timer_ticks={timer_delta}"
        )
    if fpga and peripheral_read_count != groups_for(terms) * 7:
        raise AssertionError(
            f"Unexpected accelerator operand reads for K={terms}: "
            f"{peripheral_read_count} != {groups_for(terms) * 7}"
        )
    return {
        "K": terms,
        "implementation": "FPGA_W6A8" if fpga else "CPU_W6A8_software_unpack_mac",
        "repeat": repeat,
        "cpu_instruction_delta": instruction_delta,
        "zynq_global_timer_ticks": timer_delta,
        "renode_virtual_time_us": timer_delta / GLOBAL_TIMER_HZ * 1_000_000,
        "output_int32": output if output < 0x80000000 else output - 0x100000000,
        "output_matches_reference": True,
        "peripheral_operand_byte_reads": peripheral_read_count if fpga else 0,
    }


def transfer_projection(
    weight_bytes: int,
    activation_bytes: int,
    output_bytes: int,
    weights_resident_for: int,
) -> dict:
    weight_upload_us = weight_bytes / (CPU_TO_FPGA_MBPS * 1_000_000) * 1_000_000
    activation_upload_us = activation_bytes / (CPU_TO_FPGA_MBPS * 1_000_000) * 1_000_000
    output_read_us = output_bytes / (FPGA_TO_CPU_MBPS * 1_000_000) * 1_000_000
    return {
        "weight_upload_us": weight_upload_us,
        "activation_upload_us": activation_upload_us,
        "output_read_us": output_read_us,
        "stream_all_inputs_us": weight_upload_us + activation_upload_us + output_read_us,
        "resident_weights_per_call_us": (
            weight_upload_us / weights_resident_for
            + activation_upload_us
            + output_read_us
        ),
        "weights_resident_for_inferences": weights_resident_for,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shapes", type=int, nargs="+", default=list(DEFAULT_SHAPES))
    parser.add_argument("--repeats", type=int, default=DEFAULT_REPEATS)
    args = parser.parse_args()
    if args.repeats < 1 or any(terms < 1 or terms > 1024 for terms in args.shapes):
        parser.error("repeats must be positive and each shape must be in [1, 1024]")

    raw_runs = []
    with tempfile.TemporaryDirectory(prefix="zynq_cpu_w6_fpga_w6_") as build_dir:
        directory = Path(build_dir)
        for terms in args.shapes:
            for fpga in (False, True):
                elf, symbols = build_firmware(terms, fpga, directory)
                for repeat in range(1, args.repeats + 1):
                    raw_runs.append(
                        run_one(terms, fpga, repeat, elf, symbols, directory)
                    )

    results = []
    for terms in args.shapes:
        groups = groups_for(terms)
        weight_bytes = groups * 3
        activation_bytes = groups * 4
        pair = {"K": terms, "groups_of_four": groups}
        medians = {}
        for implementation in (
            "CPU_W6A8_software_unpack_mac",
            "FPGA_W6A8",
        ):
            runs = [
                run
                for run in raw_runs
                if run["K"] == terms and run["implementation"] == implementation
            ]
            ticks = [run["zynq_global_timer_ticks"] for run in runs]
            instructions = [run["cpu_instruction_delta"] for run in runs]
            median_ticks = statistics.median(ticks)
            medians[implementation] = median_ticks / GLOBAL_TIMER_HZ * 1_000_000
            pair[implementation] = {
                "repeats": len(runs),
                "cpu_instruction_deltas": instructions,
                "median_cpu_instructions": statistics.median(instructions),
                "global_timer_ticks": ticks,
                "median_global_timer_ticks": median_ticks,
                "median_renode_virtual_time_us": medians[implementation],
                "min_renode_virtual_time_us": min(ticks) / GLOBAL_TIMER_HZ * 1_000_000,
                "max_renode_virtual_time_us": max(ticks) / GLOBAL_TIMER_HZ * 1_000_000,
            }
        outputs = {
            run["output_int32"]
            for run in raw_runs
            if run["K"] == terms
        }
        pair["outputs_match"] = len(outputs) == 1 and all(
            run["output_matches_reference"]
            for run in raw_runs
            if run["K"] == terms
        )
        if not pair["outputs_match"]:
            raise AssertionError(f"CPU W6 and FPGA W6 outputs differ at K={terms}")

        data_bytes = {
            "packed_w6_weight_bytes": weight_bytes,
            "padded_a8_activation_bytes": activation_bytes,
            "returned_accumulator_bytes": 4,
            "input_bytes_per_call": weight_bytes + activation_bytes,
            "operand_byte_reads_in_peripheral_model": groups * 7,
        }
        transfers = {
            str(inferences): transfer_projection(
                weight_bytes, activation_bytes, 4, inferences
            )
            for inferences in WEIGHT_RESIDENCY_INFERENCES
        }
        scenarios = []
        fpga_ps_time = medians["FPGA_W6A8"]
        for pl_clock in PL_CLOCKS_HZ:
            for cycles_per_group in PL_CYCLES_PER_GROUP:
                compute_us = groups * cycles_per_group / pl_clock * 1_000_000
                for residency, transfer in transfers.items():
                    total_us = (
                        fpga_ps_time
                        + transfer["resident_weights_per_call_us"]
                        + compute_us
                    )
                    scenarios.append({
                        "pl_clock_hz_assumption": pl_clock,
                        "pl_cycles_per_four_term_group_assumption": cycles_per_group,
                        "weight_residency_inferences_assumption": int(residency),
                        "pl_compute_us_assumption": compute_us,
                        "transfer_us_bandwidth_only_projection": transfer[
                            "resident_weights_per_call_us"
                        ],
                        "ps_control_renode_virtual_us": fpga_ps_time,
                        "modeled_fpga_total_us": total_us,
                        "cpu_w6_renode_virtual_us": medians[
                            "CPU_W6A8_software_unpack_mac"
                        ],
                        "modeled_fpga_to_cpu_w6_latency_ratio": (
                            total_us
                            / medians["CPU_W6A8_software_unpack_mac"]
                        ),
                        "modeled_unaccounted_latency_headroom_us": (
                            medians["CPU_W6A8_software_unpack_mac"] - total_us
                        ),
                    })
        pair["payload_and_bus_metrics"] = data_bytes
        pair["transfer_projections"] = transfers
        pair["timing_scenarios"] = scenarios
        results.append(pair)

    version_output = subprocess.run(
        ["renode", "--version"], check=True, capture_output=True, text=True
    ).stdout
    report = {
        "label": "Renode virtual timer measurements plus explicit bandwidth/PL assumptions",
        "status": "PASS",
        "renode_version": next(
            (line.strip() for line in version_output.splitlines() if line.startswith("Renode v")),
            "UNKNOWN",
        ),
        "platform": "ZedBoard/Zynq-7000, ARMv7-A Cortex-A9",
        "workload": (
            "Matched synthetic signed W6 weights and signed A8 activations. "
            "Both paths consume the same prepacked W6 and A8 byte buffers. "
            "The CPU path unpacks and multiplies in software; the FPGA path "
            "issues a fused dot-product request to the synchronous Renode "
            "PythonPeripheral."
        ),
        "method": (
            "W6 and A8 buffers are prepacked and preloaded before the timed "
            "region. Each path is timed between CPU hooks with the Zynq global "
            "timer enabled at 433333333 Hz in the Renode platform model. "
            "The FPGA path's measured PS-side virtual time covers command "
            "setup, status polling and result read but omits bridge wait states "
            "and PythonPeripheral service time. Both paths are instruction-counted "
            "as a secondary metric. Identical outputs are checked against an "
            "independent Python integer reference."
        ),
        "timing_interpretation": (
            "Global-timer deltas are Renode virtual time, not measured Zynq "
            "silicon latency. The peripheral computes synchronously and adds "
            "zero modeled service delay. The separate total-time scenarios add "
            "a bandwidth-only transfer projection and assumed PL clock/throughput; "
            "they are not Renode timings, synthesized results, or hardware claims."
        ),
        "timing_model_inputs": {
            "renode_global_timer_hz": GLOBAL_TIMER_HZ,
            "cpu_to_fpga_published_rate_mb_s": CPU_TO_FPGA_MBPS,
            "fpga_to_cpu_published_rate_mb_s": FPGA_TO_CPU_MBPS,
            "published_rate_measurement_payload_bytes": 2_097_152,
            "published_rates_source": "results/cross_board_transfer_measurements.json",
            "pl_clock_hz_scenarios_are_assumptions": list(PL_CLOCKS_HZ),
            "pl_cycles_per_four_term_group_scenarios_are_assumptions": list(
                PL_CYCLES_PER_GROUP
            ),
            "weights_resident_for_inferences_scenarios": list(
                WEIGHT_RESIDENCY_INFERENCES
            ),
            "transfer_model_caveat": (
                "Throughput-only extrapolation omits fixed transaction latency, "
                "setup, cache maintenance, and any implementation-specific traffic."
            ),
        },
        "compiler_flags": [
            "-mcpu=cortex-a9",
            "-marm",
            "-O2",
            "-ffreestanding",
            "-fno-builtin",
        ],
        "results": results,
        "raw_runs": raw_runs,
    }
    output = ROOT / "results/zynq_cpu_w6_vs_fpga_w6.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
