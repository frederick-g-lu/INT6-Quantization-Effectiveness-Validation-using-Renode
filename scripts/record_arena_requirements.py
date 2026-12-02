#!/usr/bin/env python3
"""Record the two Phase 1 arena-sizing methods without fabricating values."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tflm_project/tools/configuration"))
from project_config import PROJECT_CONFIG


def main() -> None:
    root = ROOT
    output_path = root / "results/arena_requirements.json"
    width = PROJECT_CONFIG["model"]["width_multiplier"]["value"]
    input_size = PROJECT_CONFIG["model"]["input_size"]["value"]
    selected_elf = root / "tflm_project/mobilenet_v1_int6_0p25_128_eos_s3_renode.elf"
    report = {
        "configuration": {"width_multiplier": width, "input_size": input_size, "source": "config/project.yaml"},
        "analytical_from_model_tensor_shapes": {
            "label": "Analytical",
            "arena_bytes": "NOT RUN",
            "status": "NOT RUN",
            "reason": "No model file for the selected width and input size is checked in; local TFLite/TensorFlow/ONNX parsers and converters are unavailable.",
            "required_input": "selected reduced model file and allocator-compatible tensor lifetime data",
        },
        "renode_tflm_allocator": {
            "label": "Modeled",
            "arena_bytes": "NOT RUN",
            "status": "NOT RUN",
            "reason": f"No ELF for the selected configuration exists at {selected_elf.relative_to(root)}; existing Renode scripts load archived full-model artifacts.",
            "required_input": "firmware ELF built from the selected reduced model",
        },
        "reference_full_model_failure": {
            "label": "Modeled",
            "source": "tflm_project/results_v1/sub8_cpu_fpga_comparison.md",
            "requested_bytes": 1663488,
            "available_bytes": 420036,
        },
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output_path), "analytical": "NOT RUN", "renode": "NOT RUN"}, indent=2))


if __name__ == "__main__":
    main()
