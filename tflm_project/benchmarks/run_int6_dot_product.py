#!/usr/bin/env python3
"""Run a model-derived INT6 dot-product RTL simulation and software oracle.

The weights are the first MobileNetV1 conv_stem filter from canonical
weights.hex. Activations are deterministic synthetic signed INT8 test values,
not captured MobileNet activations. The result is correctness/cycle-count
evidence for the RTL simulation, not board performance.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
RTL = PROJECT / "rtl"
WEIGHTS = PROJECT / "models_v1_int6/weights.hex"
FILTER_WEIGHTS = 27  # conv_stem shape [32, 3, 3, 3], one PyTorch-order filter


def signed6(code: int) -> int:
    return code - 64 if code & 0x20 else code


def deterministic_activations(count: int) -> list[int]:
    # Explicit full-range deterministic pattern; no RNG/library version dependency.
    return [((index * 37 + 11) % 256) - 128 for index in range(count)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groups", type=int, default=7,
                        help="groups of four lanes; default 7 covers 27 weights plus one zero pad")
    args = parser.parse_args()
    if args.groups < (FILTER_WEIGHTS + 3) // 4 or args.groups > 1024:
        parser.error("--groups must cover all 27 filter weights and be at most 1024")
    if not WEIGHTS.is_file():
        parser.error(f"missing canonical weight image: {WEIGHTS}")
    for tool in ("iverilog", "vvp"):
        if shutil.which(tool) is None:
            parser.error(f"required simulator executable not found: {tool}")

    packed_words = [int(line, 16) for line in WEIGHTS.read_text().splitlines() if line.strip()]
    if len(packed_words) < (FILTER_WEIGHTS + 3) // 4:
        parser.error("canonical image does not contain the complete conv_stem filter")
    first_codes = [signed6((packed_words[0] >> (6 * lane)) & 0x3F) for lane in range(4)]
    if first_codes != [21, 31, 25, 26]:
        parser.error(f"unexpected first conv_stem codes {first_codes}; expected [21, 31, 25, 26]")
    # Keep complete canonical words. conv_stem's 27-element output filter is
    # not 4-lane aligned, so lane 3 of word 6 belongs to the next filter; set
    # that lane's activation to zero to exclude its product without repacking.
    model_groups = (FILTER_WEIGHTS + 3) // 4
    weight_groups = packed_words[:min(args.groups, model_groups)]
    weight_groups += [0] * (args.groups - len(weight_groups))
    activations = deterministic_activations(FILTER_WEIGHTS)
    activations += [0] * (args.groups * 4 - len(activations))
    decoded_lanes = [signed6((word >> (6 * lane)) & 0x3F)
                     for word in weight_groups for lane in range(4)]
    expected = sum(w * a for w, a in zip(decoded_lanes, activations))

    activation_groups = [sum((activations[i + lane] & 0xFF) << (8 * lane)
                             for lane in range(4))
                         for i in range(0, len(activations), 4)]

    with tempfile.TemporaryDirectory(prefix="int6_dot_") as tmp:
        temp = Path(tmp)
        wfile, afile, efile = temp / "weights.hex", temp / "activations.hex", temp / "expected.hex"
        wfile.write_text("".join(f"{word:06x}\n" for word in weight_groups))
        afile.write_text("".join(f"{word:08x}\n" for word in activation_groups))
        efile.write_text(f"{expected & 0xFFFFFFFF:08x}\n")
        sim = temp / "dot_product.vvp"
        subprocess.run(["iverilog", "-g2012", "-s", "tb_int6_dot_product", "-o", str(sim),
                        str(RTL / "design_int6_dot_product.sv"),
                        str(RTL / "tb_int6_dot_product.sv")], check=True)
        subprocess.run(["vvp", str(sim), f"+weights={wfile}", f"+activations={afile}",
                        f"+expected={efile}", f"+groups={args.groups}"], check=True)

    print(f"SOFTWARE_ORACLE_PASS result={expected} model_filter_weights={FILTER_WEIGHTS} "
          f"groups={args.groups} synthetic_activation_count={len(activations)}")
    print("CLASSIFICATION: RTL-simulated correctness and modeled RTL cycles; no board timing measured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
