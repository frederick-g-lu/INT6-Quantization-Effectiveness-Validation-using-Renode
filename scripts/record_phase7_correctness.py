#!/usr/bin/env python3
"""Record Phase 7 status for the selected model without substituting an artifact."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    project = yaml.safe_load((ROOT / "config/project.yaml").read_text())
    width = project["model"]["width_multiplier"]["value"]
    input_size = project["model"]["input_size"]["value"]
    selected_model = ROOT / f"tflm_project/tflite_v1/mobilenet_v1_{width}_width_{input_size}.tflite"
    selected_elf = ROOT / f"tflm_project/mobilenet_v1_{width}_width_{input_size}_renode.elf"
    report = {
        "label": "Modeled",
        "status": "NOT RUN",
        "configuration": {"width_multiplier": width, "input_size": input_size},
        "model_hash": "UNKNOWN",
        "input_hashes": "UNKNOWN",
        "output_hashes": "UNKNOWN",
        "reason": [
            f"Selected model artifact is absent: {selected_model.relative_to(ROOT)}",
            f"Selected firmware ELF is absent: {selected_elf.relative_to(ROOT)}",
            "Reference inference packages are unavailable: tensorflow, tflite_runtime, onnxruntime, and torch.",
            "Existing Renode scripts target archived full-width artifacts and were not substituted.",
        ],
        "timing_claim": "NOT RUN; Phase 7 correctness only and no timing evidence",
        "renode_status": "NOT RUN",
        "reference_status": "NOT RUN",
    }
    output_path = ROOT / "results/phase7_correctness.json"
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output_path), "status": report["status"]}, indent=2))


if __name__ == "__main__":
    main()