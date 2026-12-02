#!/usr/bin/env python3
"""Exercise the S2 translator through the Renode PythonPeripheral interface."""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pack_codes(codes: list[int]) -> bytes:
    padded = codes + [0] * ((-len(codes)) % 4)
    return b"".join(sum(code << (lane * 6) for lane, code in enumerate(padded[index:index + 4])).to_bytes(3, "little") for index in range(0, len(padded), 4))


def main() -> None:
    output_path = ROOT / "results/phase4_renode.json"
    codes = list(range(64))
    packed = pack_codes(codes)
    with tempfile.TemporaryDirectory(prefix="phase4_renode_") as directory:
        directory_path = Path(directory)
        repl = directory_path / "eos-s3-fpga.repl"
        repl.write_text((ROOT / "tflm_project/mobilenet_inference/eos-s3-fpga-dot-product.repl").read_text().replace('filename: "tflm_project/mobilenet_inference/fpga_accelerator.py"', f'filename: "{ROOT / "tflm_project/mobilenet_inference/fpga_accelerator.py"}"'))
        script = directory_path / "translate.resc"
        commands = [
            'mach add "EOS"',
            f'machine LoadPlatformDescription @{repl}',
        ]
        commands.extend(f"sysbus WriteByte 0x20080000 {value:#04x}" if index == 0 else f"sysbus WriteByte {0x20080000 + index:#010x} {value:#04x}" for index, value in enumerate(packed))
        commands.extend([
            "sysbus WriteDoubleWord 0x40020004 0x0",
            "sysbus WriteDoubleWord 0x40020008 0x20080000",
            "sysbus WriteDoubleWord 0x4002000c 0x20081000",
            "sysbus WriteDoubleWord 0x40020010 0x40",
            "sysbus WriteDoubleWord 0x40020000 0x1",
            "sysbus ReadDoubleWord 0x40020018",
        ])
        commands.extend(f"sysbus ReadByte {0x20081000 + index:#010x}" for index in range(len(codes)))
        commands.append("quit")
        script.write_text("\n".join(commands) + "\n")
        result = subprocess.run(["renode", "--console", "--disable-xwt", "-P", "-1", str(script)], capture_output=True, text=True)
    if result.returncode != 0:
        combined_output = result.stdout + result.stderr
        raise RuntimeError(f"Renode exit code {result.returncode}; first output:\n{combined_output[:4000]}")
    values = [int(match, 16) for match in re.findall(r"^0x([0-9A-Fa-f]+)$", result.stdout, re.MULTILINE)]
    if len(values) < len(codes) + 1 or values[-len(codes) - 1] != 2:
        raise AssertionError({"tail": values[-len(codes) - 1:]})
    expected = [(code - 64 if code & 0x20 else code) & 0xFF for code in codes]
    if values[-len(codes):] != expected:
        raise AssertionError("Renode translator output mismatch")
    report = {"label": "Modeled", "status": "PASS", "operation": "S2 translator", "codes": "64 raw codes", "source": "Renode PythonPeripheral", "output": str(output_path.relative_to(ROOT))}
    output_path.write_text(__import__("json").dumps(report, indent=2) + "\n")
    print(__import__("json").dumps(report, indent=2))


if __name__ == "__main__":
    main()