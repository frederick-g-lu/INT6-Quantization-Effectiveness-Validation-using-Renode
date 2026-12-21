import json
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RTL = ROOT / "tflm_project/rtl/design_a_affine_fused_mac4.sv"
TESTBENCH = ROOT / "tflm_project/rtl/tb_design_a_affine_fused_mac4.sv"
OUTPUT = ROOT / "results/affine_int6_mac_validation.json"


def main():
    with tempfile.TemporaryDirectory(prefix="affine-int6-") as temporary:
        executable = Path(temporary) / "affine_mac_tb"
        compile_result = subprocess.run(
            ["iverilog", "-g2012", "-s", "tb_design_a_affine_fused_mac4", "-o", str(executable), str(RTL), str(TESTBENCH)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if compile_result.returncode:
            raise RuntimeError(compile_result.stdout + compile_result.stderr)
        simulation = subprocess.run(["vvp", str(executable)], cwd=ROOT, capture_output=True, text=True)
        output = simulation.stdout + simulation.stderr
        if simulation.returncode or "PASS affine INT6 x affine A8 MAC vectors=1001" not in output:
            raise RuntimeError(output)
    report = {
        "status": "PASS",
        "primitive": "four-lane affine W6A8 centered integer MAC",
        "vectors": 1001,
        "coverage": [
            "zero points at endpoints and interior values",
            "unsigned W6 and A8 code endpoints",
            "signed 32-bit accumulators",
            "simulator-generated pseudo-random operand vectors",
        ],
        "simulator": "Icarus Verilog",
        "result": "all RTL outputs matched an independently computed integer reference",
    }
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
