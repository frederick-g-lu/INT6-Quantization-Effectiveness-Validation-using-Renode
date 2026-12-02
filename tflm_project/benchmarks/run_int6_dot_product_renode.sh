#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
REPL_TEMPLATE="$ROOT/mobilenet_inference/eos-s3-fpga-dot-product.repl"
RESC_TEMPLATE="$ROOT/mobilenet_inference/int6_dot_product_renode.resc"
TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

REPL="$TMP_DIR/eos-s3-fpga-dot-product.repl"
RESC="$TMP_DIR/int6_dot_product_renode.resc"
sed "s#filename: \"tflm_project/mobilenet_inference/fpga_accelerator.py\"#filename: \"$ROOT/mobilenet_inference/fpga_accelerator.py\"#" \
    "$REPL_TEMPLATE" > "$REPL"
sed "s#@tflm_project/mobilenet_inference/eos-s3-fpga-dot-product.repl#@$REPL#" \
    "$RESC_TEMPLATE" > "$RESC"

LOG="$TMP_DIR/renode.log"
renode --console --disable-xwt -P -1 "$RESC" | tee "$LOG"

grep -Fq '0x00000002' "$LOG"
grep -Fq '0xFFFFFB25' "$LOG"
grep -Fq '0x00000007' "$LOG"
printf 'RENODE_SIM_PASS result=-1243 groups=7 modeled_cycles=7 classification=Renode-functional\n'
