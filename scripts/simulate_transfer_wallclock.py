#!/usr/bin/env python3
"""Illustrative transfer-only lower-bound comparison for EOS S3 dot products.

This is a sensitivity calculation, not a hardware/RTL simulation. It reports
one-, three-, and five-Wishbone-cycle/access cases at the documented 10 MHz
clock (only the one-cycle value is a lower-bound scenario, not a measurement).
CPU cycles are legacy analytical loop estimates documented in README.md. The
model omits driver CPU time, synchronization beyond the selected cycle factor,
stalls, FPGA compute, and call batching.
"""

import csv
import sys


CPU_HZ = 80_000_000
WISHBONE_CLOCK_HZ = 10_000_000
WISHBONE_CYCLES_PER_ACCESS = (1, 3, 5)
CPU_CYCLES_PER_GROUP = {
    "CPU_INT8": (17.0, 19.0),
    "CPU_INT6_W6A8": (23.3, 25.3),
}
DOT_LENGTHS = (9, 27, 32, 512, 1024)


def estimate_for_dot_length(k):
    """Return analytical CPU estimates and assumed transfer scenarios."""
    if k < 0:
        raise ValueError("dot-product length must be non-negative")
    groups = (k + 3) // 4
    int8 = tuple(cycles * groups / CPU_HZ * 1e6
                 for cycles in CPU_CYCLES_PER_GROUP["CPU_INT8"])
    int6 = tuple(cycles * groups / CPU_HZ * 1e6
                 for cycles in CPU_CYCLES_PER_GROUP["CPU_INT6_W6A8"])
    accesses = 8 + 2 * groups  # 8 call-control accesses + weight/activation per group
    transfer_us = {
        cycles: accesses * cycles / WISHBONE_CLOCK_HZ * 1e6
        for cycles in WISHBONE_CYCLES_PER_ACCESS
    }
    return {
        "k_terms": k,
        "groups_of_4": groups,
        "cpu_int8_us": int8,
        "cpu_int6_w6a8_us": int6,
        "fpga_access_count_model": accesses,
        "transfer_us_by_wishbone_cycles_per_access": transfer_us,
    }


def main():
    writer = csv.writer(sys.stdout)
    writer.writerow((
        "K_terms", "groups_of_4", "cpu_int8_us_low", "cpu_int8_us_high",
        "cpu_int6_w6a8_us_low", "cpu_int6_w6a8_us_high",
        "fpga_access_count_model_W", "floor_1_wb_cycle_us",
        "scenario_3_wb_cycles_us", "scenario_5_wb_cycles_us",
    ))
    for k in DOT_LENGTHS:
        estimate = estimate_for_dot_length(k)
        transfer = estimate["transfer_us_by_wishbone_cycles_per_access"]
        writer.writerow((
            k,
            estimate["groups_of_4"],
            *[f"{x:.3f}" for x in estimate["cpu_int8_us"]],
            *[f"{x:.3f}" for x in estimate["cpu_int6_w6a8_us"]],
            estimate["fpga_access_count_model"],
            f"{transfer[1]:.3f}", f"{transfer[3]:.3f}", f"{transfer[5]:.3f}",
        ))


if __name__ == "__main__":
    main()
