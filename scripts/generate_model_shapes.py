#!/usr/bin/env python3
"""Generate conceptual width-scaled layer shapes from the checked-in manifest."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tflm_project/tools/configuration"))
from project_config import PROJECT_CONFIG


def scaled_shape(name: str, shape: list[int], width: float) -> list[int]:
    scale = lambda value: int(value * width + 0.5)
    if name == "classifier":
        return [shape[0], scale(shape[1])]
    if "conv_pw" in name:
        return [scale(shape[0]), scale(shape[1]), shape[2], shape[3]]
    if "conv_dw" in name or name == "conv_stem":
        return [scale(shape[0]), *shape[1:]]
    raise ValueError(f"unsupported manifest layer: {name}")


def main() -> None:
    root = ROOT
    manifest_path = root / "tflm_project/results_v1/mobilenet_v1_int6_weight_manifest.json"
    output_path = root / "results/model_shapes.json"
    manifest = json.loads(manifest_path.read_text())
    widths = PROJECT_CONFIG["model_shapes"]["widths"]
    input_size = PROJECT_CONFIG["model_shapes"]["input_size"]
    report = {
        "label": "Analytical",
        "source_manifest": str(manifest_path.relative_to(root)),
        "input_size": {"value": input_size, "unit": "pixels", "source": "config/project.yaml"},
        "width_scaling_rule": "scale channel dimensions by width and round half up; preserve classifier output dimension",
        "width_scaling_rule_label": "Assumption",
        "widths": {},
    }
    for width in widths:
        rows = []
        for layer in manifest["layers"]:
            shape = scaled_shape(layer["name"], layer["shape"], width)
            macs_per_output = 1
            for dimension in shape[1:]:
                macs_per_output *= dimension
            rows.append({
                "name": layer["name"],
                "source_shape": layer["shape"],
                "scaled_shape": shape,
                "output_channels_or_units": shape[0],
                "mac_count_per_output": macs_per_output,
                "weight_mac_count": shape[0] * macs_per_output,
                "whole_layer_mac_count": "NOT RUN: activation spatial shape is not present in the weight manifest",
            })
        report["widths"][str(width)] = rows
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output_path), "widths": widths, "input_size": input_size}, indent=2))


if __name__ == "__main__":
    main()
