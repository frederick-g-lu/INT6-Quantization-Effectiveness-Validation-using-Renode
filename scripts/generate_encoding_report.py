#!/usr/bin/env python3
"""Generate the Phase 1 encoding report from the checked-in manifest."""
import argparse
import json
from collections import Counter
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=root / "tflm_project/results_v1/mobilenet_v1_int6_weight_manifest.json")
    parser.add_argument("--aimet-config", type=Path, default=root / "tflm_project/models_v1_int6/aimet_config.json")
    parser.add_argument("--output", type=Path, default=root / "results/encoding_report.json")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    aimet_config = json.loads(args.aimet_config.read_text())
    offsets = [float(item["offset"]) for layer in manifest["layers"] for item in layer["encoding_metadata"]]
    counts = Counter(offsets)
    symmetric_value = aimet_config["defaults"]["params"]["is_symmetric"]
    is_symmetric = symmetric_value if isinstance(symmetric_value, bool) else symmetric_value.lower() == "true"
    report = {
        "label": "Analytical",
        "source_manifest": str(args.manifest.relative_to(root)),
        "quantization_scheme": manifest["quantization_scheme"],
        "granularity": manifest["granularity"],
        "weight_bits": manifest["weight_bits"],
        "activation_bits": manifest["activation_bits"],
        "source_aimet_config": str(args.aimet_config.relative_to(root)),
        "weight_encoding_mode": "symmetric" if is_symmetric else "asymmetric affine",
        "is_symmetric": is_symmetric,
        "channel_count": len(offsets),
        "offsets": {"min": min(offsets), "max": max(offsets), "unique": len(counts), "counts": dict(sorted(counts.items()))},
        "hardware_integer_interpretation": "sign_extend_6(unsigned_code) in [-32, 31]",
        "affine_interpretation": "real = delta * (unsigned_code + offset), per channel",
        "signed_interpretation_matches_affine": is_symmetric and all(offset == -32.0 for offset in offsets),
        "offsets_recorded_in_manifest": all("offset" in item for layer in manifest["layers"] for item in layer["encoding_metadata"]),
        "note": "AIMET offsets are metadata and are not replaced by sign extension.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "channel_count": len(offsets), "is_symmetric": is_symmetric}, indent=2))


if __name__ == "__main__":
    main()