#!/usr/bin/env python3
"""Validate Phase 4 translator and fused RTL paths against Phase 2 vectors."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tflm_project/mobilenet_inference"))
from int6_to_int8 import translate_packed


def pack_codes(codes: list[int]) -> bytes:
    padded = list(codes) + [0] * ((-len(codes)) % 4)
    return b"".join(sum(code << (lane * 6) for lane, code in enumerate(padded[index:index + 4])).to_bytes(3, "little") for index in range(0, len(padded), 4))


def signed(code: int) -> int:
    return code - 64 if code & 0x20 else code


def main() -> None:
    output_path = ROOT / "results/phase4_correctness.json"
    golden = json.loads((ROOT / "results/golden_vectors.json").read_text())
    model_vector = [vector for vector in golden["vectors"] if vector["pattern"] == "model_weights_random_activations"]
    python_checks = 0
    for code in range(64):
        codes = [code, 0, 0, 0]
        assert list(translate_packed(pack_codes(codes), 1)) == [signed(code) & 0xFF]
        python_checks += 1
    for vector in model_vector:
        raw = pack_codes(vector["weights_raw_int6"])
        expected = bytes(value & 0xFF for value in (signed(code) for code in vector["weights_raw_int6"]))
        assert translate_packed(raw, vector["K"]) == expected
        python_checks += 1
    iverilog = subprocess.run(["command", "-v", "iverilog"], shell=True, capture_output=True, text=True).returncode == 0
    if not iverilog:
        raise RuntimeError("iverilog is unavailable")
    with tempfile.TemporaryDirectory(prefix="phase4_rtl_") as directory:
        simulation = Path(directory) / "dot.vvp"
        subprocess.run(["iverilog", "-g2012", "-s", "tb_int6_translator", "-o", str(simulation), str(ROOT / "tflm_project/rtl/design_int6_translator.sv"), str(ROOT / "tflm_project/rtl/tb_int6_translator.sv")], check=True)
        translator_output = subprocess.run(["vvp", str(simulation)], check=True, capture_output=True, text=True).stdout
        assert "RTL_SIM_PASS" in translator_output
        s3_results = []
        for vector in model_vector:
            groups = (vector["K"] + 3) // 4
            weights_path = Path(directory) / f"weights_{vector['workload']}.hex"
            activations_path = Path(directory) / f"activations_{vector['workload']}.hex"
            expected_path = Path(directory) / f"expected_{vector['workload']}.hex"
            packed = pack_codes(vector["weights_raw_int6"])
            weights_path.write_text("\n".join(f"{int.from_bytes(packed[index:index + 3], 'little'):06x}" for index in range(0, len(packed), 3)) + "\n")
            activations = list(vector["activations_int8"]) + [0] * (groups * 4 - vector["K"])
            activations_path.write_text("\n".join(f"{int.from_bytes(bytes(value & 0xff for value in activations[index:index + 4]), 'little'):08x}" for index in range(0, len(activations), 4)) + "\n")
            expected_path.write_text(f"{vector['expected_acc_int32'] & 0xffffffff:08x}\n")
            subprocess.run(["iverilog", "-g2012", "-s", "tb_int6_dot_product", "-o", str(simulation), str(ROOT / "tflm_project/rtl/design_int6_dot_product.sv"), str(ROOT / "tflm_project/rtl/tb_int6_dot_product.sv")], check=True)
            result = subprocess.run(["vvp", str(simulation), f"+weights={weights_path}", f"+activations={activations_path}", f"+expected={expected_path}", f"+groups={groups}"], check=True, capture_output=True, text=True).stdout
            assert "RTL_SIM_PASS" in result
            s3_results.append({"workload": vector["workload"], "K": vector["K"], "groups": groups, "status": "RTL-simulated"})
    report = {"label": "RTL-simulated", "s2_python_translator": {"status": "PASS", "checks": python_checks}, "s2_rtl_translator": {"status": "PASS", "checks": "64 codes x 4 lanes"}, "s3_fused_dot": s3_results}
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output_path), "status": "PASS", "s3_workloads": len(s3_results)}, indent=2))


if __name__ == "__main__":
    main()
