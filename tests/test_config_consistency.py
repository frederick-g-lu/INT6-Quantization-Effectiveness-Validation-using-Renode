#!/usr/bin/env python3
"""Phase 1 guard against duplicate authoritative values in project scripts."""
import ast
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_phase1_values_have_one_authoritative_source():
    config = yaml.safe_load((ROOT / "config/project.yaml").read_text())
    weight_bits = config["model"]["weight_bits"]["value"]
    activation_bits = config["model"]["activation_bits"]["value"]
    base_address = config["accelerator"]["base_address"]["value"]

    project_root = ROOT / "tflm_project"
    scripts = [
        path for path in project_root.rglob("*.py")
        if "__pycache__" not in path.parts and "tflm" not in path.relative_to(project_root).parts
    ]
    violations = []
    for path in scripts:
        text = path.read_text()
        if re.search(r"^\s*ACT_BW\s*=\s*8\b", text, re.MULTILINE):
            violations.append(f"{path}: hard-coded ACT_BW")
        if re.search(r"0x40020000", text):
            violations.append(f"{path}: hard-coded accelerator address")

    assert weight_bits == 6 and activation_bits == 8, (weight_bits, activation_bits)
    assert base_address == "0x40020000", base_address
    assert not violations, "\n".join(violations)


def test_quantization_sweep_includes_4_6_and_8_bit_weights():
    source = ROOT / "tflm_project/tools/quantization/quantize_v1.py"
    module = ast.parse(source.read_text())
    assignment = next(
        node for node in module.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "BIT_WIDTHS"
                for target in node.targets)
    )
    assert ast.literal_eval(assignment.value) == [8, 6, 4]
