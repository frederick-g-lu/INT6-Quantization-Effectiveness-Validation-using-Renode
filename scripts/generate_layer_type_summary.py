#!/usr/bin/env python3
"""Summarize manifest-derived layer types without inventing activation totals."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
shapes = json.loads((ROOT / "results/model_shapes.json").read_text())
report = {"label": "Analytical", "status": "PASS_WITH_WHOLE_NETWORK_PENDING", "input_size": shapes["input_size"], "widths": {}}
for width, layers in shapes["widths"].items():
    groups = defaultdict(lambda: {"layer_count": 0, "K_values": [], "G_values": [], "weight_mac_count": 0})
    for layer in layers:
        name = layer["name"]
        kind = "stem" if name == "conv_stem" else "depthwise" if "conv_dw" in name else "pointwise" if "conv_pw" in name else "fc" if name == "classifier" else "other"
        item = groups[kind]
        item["layer_count"] += 1
        item["K_values"].append(layer["mac_count_per_output"])
        item["G_values"].append((layer["mac_count_per_output"] + 3) // 4)
        item["weight_mac_count"] += layer["weight_mac_count"]
    report["widths"][width] = {"layer_types": dict(groups), "whole_network_latency": "PENDING_SOURCE", "whole_network_energy": "PENDING_SOURCE", "reason": "Activation spatial MAC totals are absent from the manifest."}
output = ROOT / "results/whole_network_layer_types.json"
output.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"output": str(output), "status": report["status"]}, indent=2))
