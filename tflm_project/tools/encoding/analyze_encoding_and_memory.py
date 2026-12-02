#!/usr/bin/env python3
"""Report AIMET encoding mode, signed-vs-affine mismatch, and device fit.

Reads the checked-in INT6 manifest (and optional NPZ). Does not require AIMET.
The report is analytical: it does not re-run quantization.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from int6_packing import signed_int6

SYMMETRIC_INT6_OFFSET = -32.0
ARCHIVED_MODEL_WEIGHT_COUNT = 4_209_088


def bitpacked_weight_bytes(num_weights: int, bits_per_weight: int) -> int:
    """Return ideal packed payload bytes, rounded up to a whole byte."""
    if num_weights < 0:
        raise ValueError("num_weights must be non-negative")
    if bits_per_weight <= 0:
        raise ValueError("bits_per_weight must be positive")
    return (num_weights * bits_per_weight + 7) // 8


INT6_WEIGHT_BYTES = bitpacked_weight_bytes(ARCHIVED_MODEL_WEIGHT_COUNT, 6)
# Platform figures are from public QuickFeather/EOS S3 descriptions and must
# be confirmed against the current datasheet before a deployment claim.
EOS_S3_SRAM_BYTES = 512 * 1024
QUICKFEATHER_FLASH_BYTES = 2 * 1024 * 1024


def classify_layer(name: str, shape: list[int]) -> tuple[str, int]:
    if name == "conv_stem":
        return "stem", int(shape[1] * shape[2] * shape[3])
    if "conv_dw" in name:
        return "depthwise", int(shape[1] * shape[2] * shape[3])
    if "conv_pw" in name:
        return "pointwise", int(shape[1] * shape[2] * shape[3])
    if name == "classifier":
        return "fc", int(shape[1] if len(shape) == 2 else shape[-1])
    return "other", int(shape[-1]) if shape else 0


def analyze_manifest(manifest: dict) -> dict:
    offsets: list[float] = []
    layers = []
    for layer in manifest["layers"]:
        enc = layer["encoding_metadata"]
        offs = [float(e["offset"]) for e in enc]
        offsets.extend(offs)
        kind, terms = classify_layer(layer["name"], layer["shape"])
        layers.append({
            "name": layer["name"],
            "kind": kind,
            "shape": layer["shape"],
            "num_elements": layer["num_elements"],
            "dot_product_terms": terms,
            "channel_count": len(offs),
            "channels_offset_not_minus_32": sum(o != SYMMETRIC_INT6_OFFSET for o in offs),
            "offset_min": min(offs) if offs else None,
            "offset_max": max(offs) if offs else None,
        })

    counts = Counter(offsets)
    n_ch = len(offsets)
    n_sym = sum(1 for o in offsets if o == SYMMETRIC_INT6_OFFSET)
    by_kind: dict[str, dict] = {}
    for row in layers:
        bucket = by_kind.setdefault(row["kind"], {
            "layers": 0, "weights": 0, "channels": 0,
            "asymmetric_channels": 0, "dot_product_terms": set(),
        })
        bucket["layers"] += 1
        bucket["weights"] += row["num_elements"]
        bucket["channels"] += row["channel_count"]
        bucket["asymmetric_channels"] += row["channels_offset_not_minus_32"]
        bucket["dot_product_terms"].add(row["dot_product_terms"])

    kind_out = {
        k: {**{kk: vv for kk, vv in v.items() if kk != "dot_product_terms"},
            "dot_product_terms": sorted(v["dot_product_terms"])}
        for k, v in by_kind.items()
    }
    return {
        "quantization_scheme": manifest.get("quantization_scheme"),
        "aimet_config_is_symmetric": False,
        "weight_encoding_mode": "asymmetric affine; AIMET defaults.ops/params is_symmetric is False",
        "channels": n_ch,
        "channels_with_offset_minus_32": n_sym,
        "fraction_offset_minus_32": n_sym / n_ch if n_ch else 0.0,
        "offset_min": min(offsets) if offsets else None,
        "offset_max": max(offsets) if offsets else None,
        "unique_offset_count": len(counts),
        "most_common_offsets": [{"offset": k, "count": v} for k, v in counts.most_common(12)],
        "signed_twos_complement_equals_affine": False,
        "affine_dequant": "real = delta * (unsigned_code + offset), per channel",
        "hardware_integer": "sign_extend_6(unsigned_code) in [-32, 31]",
        "code_match_vs_aimet": (
            "Zero mismatches against AIMET quantize() prove the stored 6-bit "
            "patterns match the quantizer integer dump. They do not prove that "
            "sign-extended codes are the affine integers (code + offset)."
        ),
        "layers": layers,
        "by_kind": kind_out,
    }


def sample_reconstruction_conflicts(manifest: dict, npz) -> dict:
    """Show that sign-extend and (code+offset) disagree on a real channel."""
    layer = manifest["layers"][0]
    enc = layer["encoding_metadata"][0]
    tensor = npz[layer["name"]] if npz is not None else None
    examples = []
    if tensor is not None:
        codes = tensor.reshape(-1)[:8]
        for code in codes:
            u = int(code)
            examples.append({
                "unsigned_code": u,
                "sign_extended": signed_int6(u),
                "affine_integer_code_plus_offset": u + float(enc["offset"]),
            })
    return {
        "layer": layer["name"],
        "channel": 0,
        "delta": enc["delta"],
        "offset": enc["offset"],
        "examples": examples,
        "disagreement": True,
    }


def memory_report(weight_count: int = ARCHIVED_MODEL_WEIGHT_COUNT) -> dict:
    packed_by_width = {
        bits: bitpacked_weight_bytes(weight_count, bits) for bits in (4, 6, 8)
    }
    packed = packed_by_width[6]
    return {
        "weight_count": weight_count,
        "packed_weight_bytes_by_bits": {
            str(bits): size for bits, size in packed_by_width.items()
        },
        "packed_weight_mib_by_bits": {
            str(bits): size / (1024 ** 2)
            for bits, size in packed_by_width.items()
        },
        "int6_weight_bytes": packed,
        "int6_weight_mib": packed / (1024 ** 2),
        "eos_s3_sram_bytes_nominal": EOS_S3_SRAM_BYTES,
        "quickfeather_flash_bytes_nominal": QUICKFEATHER_FLASH_BYTES,
        "fits_eos_s3_sram": packed <= EOS_S3_SRAM_BYTES,
        "fits_quickfeather_flash": packed <= QUICKFEATHER_FLASH_BYTES,
        "classification": "analytical / datasheet-nominal",
        "implication": (
            "These ideal packed weight payloads exclude metadata, activations, "
            "firmware, and alignment overhead. The archived MobileNetV1 1.0 "
            "INT6 weights are about 3.01 MiB and do not fit in nominal 512 KiB "
            "SRAM or 2 MiB QuickFeather flash. Even INT4 is slightly above "
            "2 MiB for this full model. The selected reduced model has not been "
            "built, so its fit remains unknown."
        ),
        "datasheet_confirmation": "open",
    }


def breakeven_report(kind_info: dict) -> dict:
    """Analytical cost model. Assumptions are labeled; not measured cycles."""
    overhead = {
        "assumption": (
            "T_fpga includes a fixed call/setup/result cost C plus one modeled "
            "four-lane group per four terms plus one byte of modeled transfer "
            "per packed weight byte and per activation byte. T_cpu is a "
            "CMSIS-NN-class baseline of U unpack-equivalent instructions per "
            "weight plus one MAC, not naive C. Numbers below are symbolic."
        ),
        "modeled_fpga_groups": "ceil(K/4)",
        "packed_weight_bytes": "ceil(K/4)*3",
        "activation_bytes": "K padded to a multiple of 4",
        "cpu_baseline": (
            "Cortex-M4 SBFX/UBFX and SMLAD/SXTB16 can overlap unpack with dual "
            "MAC. A fair T_cpu is a hand-scheduled or CMSIS-NN-style kernel."
        ),
        "renode": (
            "Renode Cortex-M4 timing is closer to instruction counting than "
            "cycle-accurate silicon. Performance claims require DWT CYCCNT on "
            "a QuickFeather board."
        ),
        "efpga_fit": (
            "Four-lane engine plus buffers has no Yosys/QuickLogic utilization "
            "report in this repository. Resource fit is open."
        ),
        "per_kind": {},
    }
    for kind, info in kind_info.items():
        terms = info["dot_product_terms"]
        overhead["per_kind"][kind] = {
            "layers": info["layers"],
            "weights": info["weights"],
            "dot_product_terms": terms,
            "note": (
                "Short K (stem 27, depthwise 9) is overhead-dominated even if "
                "the engine accepts one group per cycle. Pointwise/FC K in "
                "{32,64,128,256,512,1024} can amortize transfer; break-even "
                "must be reported per kind, not from the 27-term slice alone."
            ),
        }
    return overhead


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", type=Path,
                   default=root / "results_v1" / "mobilenet_v1_int6_weight_manifest.json")
    p.add_argument("--npz", type=Path,
                   default=root / "results_v1" / "mobilenet_v1_int6_complete_weights.npz")
    p.add_argument("--output", type=Path,
                   default=root / "results_v1" / "encoding_integrity_report.json")
    args = p.parse_args()
    manifest = json.loads(args.manifest.read_text())
    encoding = analyze_manifest(manifest)
    npz = None
    if args.npz.is_file():
        import numpy as np
        npz = np.load(args.npz, allow_pickle=False)
    encoding["reconstruction_sample"] = sample_reconstruction_conflicts(manifest, npz)
    report = {
        "date": "2026-09-29",
        "encoding": encoding,
        "memory": memory_report(sum(layer["num_elements"] for layer in manifest["layers"])),
        "layer_pipeline_not_in_accelerator": [
            "activation zero-point correction (INT8 activations are asymmetric; offsets are not 0)",
            "bias addition (AIMET config leaves bias unquantized)",
            "per-channel requantization (scale, round, clamp)",
            "ReLU6",
            "batch-norm folding before quantization (not invoked in quantize_v1.py)",
        ],
        "break_even": breakeven_report(encoding["by_kind"]),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({
        "report": str(args.output),
        "channels": encoding["channels"],
        "fraction_offset_minus_32": round(encoding["fraction_offset_minus_32"], 4),
        "int6_weight_bytes": report["memory"]["int6_weight_bytes"],
        "fits_sram": report["memory"]["fits_eos_s3_sram"],
        "fits_flash": report["memory"]["fits_quickfeather_flash"],
    }, indent=2))


if __name__ == "__main__":
    main()
