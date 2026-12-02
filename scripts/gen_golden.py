#!/usr/bin/env python3
"""Generate deterministic Phase 2 raw INT6-by-INT8 dot-product vectors."""
from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tflm_project/tools/configuration"))
sys.path.insert(0, str(ROOT / "tflm_project/tools/encoding"))
from int6_packing import signed_int6, unpack_int6_values
from project_config import PROJECT_CONFIG


def read_codes(path: Path) -> list[int]:
    packed = b"".join(int(line, 16).to_bytes(3, "little") for line in path.read_text().split())
    return unpack_int6_values(packed)


def signed_activation(value: int) -> int:
    if not -128 <= value <= 127:
        raise ValueError(value)
    return value


def dot_product(weights: list[int], activations: list[int]) -> int:
    accumulator = 0
    for weight, activation in zip(weights, activations):
        accumulator = (accumulator + signed_int6(weight) * signed_activation(activation)) & 0xFFFFFFFF
    return accumulator - 0x100000000 if accumulator & 0x80000000 else accumulator


def choose_layers(manifest: dict) -> dict[str, dict]:
    layers = manifest["layers"]
    stem = next(layer for layer in layers if layer["name"] == "conv_stem")
    depthwise = next(layer for layer in layers if "conv_dw" in layer["name"])
    pointwise = [layer for layer in layers if "conv_pw" in layer["name"]]
    pointwise.sort(key=lambda layer: layer["shape"][1])
    return {
        "stem": stem,
        "depthwise": depthwise,
        "pointwise_small": pointwise[0],
        "pointwise_medium": pointwise[len(pointwise) // 2],
        "pointwise_large": pointwise[-1],
        "fc": next(layer for layer in layers if layer["name"] == "classifier"),
    }


def main() -> None:
    manifest_path = ROOT / "tflm_project/results_v1/mobilenet_v1_int6_weight_manifest.json"
    weights_path = ROOT / PROJECT_CONFIG["golden"]["weights_hex"]
    output_path = ROOT / PROJECT_CONFIG["golden"]["output"]
    hash_path = ROOT / PROJECT_CONFIG["golden"]["hash"]
    seed = PROJECT_CONFIG["golden"]["random_seed"]["value"]
    manifest = json.loads(manifest_path.read_text())
    codes = read_codes(weights_path)
    selected = choose_layers(manifest)
    offsets = {layer["name"]: sum(item["num_elements"] for item in manifest["layers"][:index]) for index, layer in enumerate(manifest["layers"])}
    rng = random.Random(seed)
    vectors = []
    patterns = ["all_min", "all_max", "alternating", "random"]
    for workload, layer in selected.items():
        start = offsets[layer["name"]]
        length = layer["shape"][1] * layer["shape"][2] * layer["shape"][3] if workload in ("stem", "depthwise") else layer["shape"][1]
        real_weights = [codes[start + index] for index in range(length)]
        for pattern in patterns:
            if pattern == "all_min":
                weights, activations = [32] * length, [-128] * length
            elif pattern == "all_max":
                weights, activations = [31] * length, [127] * length
            elif pattern == "alternating":
                weights = [32 if index % 2 == 0 else 31 for index in range(length)]
                activations = [-128 if index % 2 == 0 else 127 for index in range(length)]
            else:
                weights = [rng.randrange(64) for _ in range(length)]
                activations = [rng.randrange(-128, 128) for _ in range(length)]
            vectors.append({
                "workload": workload,
                "layer": layer["name"],
                "K": length,
                "packed_code_count": ((length + 3) // 4) * 4,
                "padding_codes": (-length) % 4,
                "padding_included_in_packed_test": True,
                "pattern": pattern,
                "weights_raw_int6": weights,
                "activations_int8": activations,
                "expected_acc_int32": dot_product(weights, activations),
            })
        vectors.append({
            "workload": workload,
            "layer": layer["name"],
            "K": length,
            "packed_code_count": ((length + 3) // 4) * 4,
            "padding_codes": (-length) % 4,
            "padding_included_in_packed_test": True,
            "pattern": "model_weights_random_activations",
            "weights_raw_int6": real_weights,
            "activations_int8": [rng.randrange(-128, 128) for _ in range(length)],
            "expected_acc_int32": None,
        })
        vectors[-1]["expected_acc_int32"] = dot_product(vectors[-1]["weights_raw_int6"], vectors[-1]["activations_int8"])
    report = {
        "label": "Analytical",
        "contract": "docs/KERNEL_CONTRACT.md",
        "manifest": str(manifest_path.relative_to(ROOT)),
        "weights_hex": str(weights_path.relative_to(ROOT)),
        "weights_hex_sha256": hashlib.sha256(weights_path.read_bytes()).hexdigest(),
        "random_seed": {"value": seed, "label": "Assumption", "source": "config/project.yaml"},
        "workload_selection": "stem and depthwise use the first matching layer; pointwise small/medium/large use the lowest, middle, and highest actual input-channel shapes; fc uses classifier",
        "vectors": vectors,
    }
    encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(encoded)
    digest = hashlib.sha256(encoded).hexdigest()
    hash_path.write_text(f"{digest}  {output_path.relative_to(ROOT)}\n")
    print(json.dumps({"output": str(output_path), "hash": str(hash_path), "vectors": len(vectors), "sha256": digest}, indent=2))


if __name__ == "__main__":
    main()
