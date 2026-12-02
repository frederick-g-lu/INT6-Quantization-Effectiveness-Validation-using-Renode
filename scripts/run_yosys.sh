#!/usr/bin/env bash
set -u

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
RTL="$ROOT/tflm_project/rtl"
LOG_DIR="$ROOT/results/logs"

if ! command -v yosys >/dev/null 2>&1; then
    printf '%s\n' 'NOT RUN: yosys is not installed' >&2
    exit 1
fi

mkdir -p "$LOG_DIR"
status=0

run_module() {
    local module=$1
    shift
    local files=("$@")
    local log="$LOG_DIR/yosys_${module}.log"
    : > "$log"
    yosys -p "read_verilog -sv ${files[*]}; synth -top $module; stat" >> "$log" 2>&1 || status=1
    yosys -p "read_verilog -sv ${files[*]}; synth -lut 4 -top $module; stat" >> "$log" 2>&1 || status=1
}

run_module design_a_unpack \
    "$RTL/design_a_unpack.sv"
run_module design_a_fused_mac_lane \
    "$RTL/design_a_fused_mac_lane.sv"
run_module design_a_top \
    "$RTL/design_a_top.sv" "$RTL/design_a_fused_mac_lane.sv"
run_module design_int6_translator \
    "$RTL/design_int6_translator.sv"

if [[ $status -ne 0 ]]; then
    printf '%s\n' 'Yosys synthesis failed; inspect results/logs/yosys_*.log' >&2
    exit "$status"
fi
printf '%s\n' 'YOSYS_PASS: generic synthesis and LUT4 synthesis logs written to results/logs/'