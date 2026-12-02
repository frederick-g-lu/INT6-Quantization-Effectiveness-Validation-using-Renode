#!/usr/bin/env python3
"""Generate manifest-derived packed and INT8-expanded weight-size tables."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def scaled_shape(name, shape, width):
    scale = lambda value: int(value * width + 0.5)
    if name == "classifier":
        return [shape[0], scale(shape[1])]
    if "conv_pw" in name:
        return [scale(shape[0]), scale(shape[1]), shape[2], shape[3]]
    return [scale(shape[0]), *shape[1:]]


def main():
    manifest_path = ROOT / "tflm_project/results_v1/mobilenet_v1_int6_weight_manifest.json"
    output_path = ROOT / "results/phase4_memory_bounds.json"
    manifest = json.loads(manifest_path.read_text())
    widths = [0.25, 0.5, 1.0]
    layers = []
    totals = {str(width): {"packed_int6_weight_bytes": 0, "expanded_int8_weight_bytes": 0} for width in widths}
    for layer in manifest["layers"]:
        row = {"name": layer["name"], "widths": {}}
        for width in widths:
            shape = scaled_shape(layer["name"], layer["shape"], width)
            elements = 1
            for dimension in shape:
                elements *= dimension
            packed = (elements * 6 + 7) // 8
            row["widths"][str(width)] = {"shape": shape, "packed_int6_weight_bytes": packed, "expanded_int8_weight_bytes": elements}
            totals[str(width)]["packed_int6_weight_bytes"] += packed
            totals[str(width)]["expanded_int8_weight_bytes"] += elements
        layers.append(row)
    report = {
        "label": "Analytical",
        "source_manifest": str(manifest_path.relative_to(ROOT)),
        "layers": layers,
        "totals": totals,
        "target_sram_fit": "UNKNOWN",
        "target_sram_source": "docs/OPEN_QUESTIONS.md",
        "idealized_s2_bound": "S2 per-inference cost equals S4 per-inference cost when transfer cost is zero and fabric cost is minimum; S2 cannot beat S4 on latency.",
    }
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output_path), "status": "PASS"}, indent=2))


if __name__ == "__main__":
    main()