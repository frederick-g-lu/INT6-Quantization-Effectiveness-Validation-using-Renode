from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x43C00000
WEIGHTS = 0x10000000
ACTIVATIONS = 0x10001000
TRANSLATED = 0x10002000


def packed_i6(values: list[int]) -> bytes:
    codes = [value & 0x3F for value in values]
    codes.extend([0] * (-len(codes) % 4))
    result = bytearray()
    for offset in range(0, len(codes), 4):
        word = sum(code << (6 * lane) for lane, code in enumerate(codes[offset:offset + 4]))
        result.extend(word.to_bytes(3, "little"))
    return bytes(result)


def main() -> None:
    translator_codes = list(range(64))
    packed_codes = packed_i6(translator_codes)
    golden = json.loads((ROOT / "results/golden_vectors.json").read_text())
    vectors = [vector for vector in golden["vectors"] if vector["pattern"] == "model_weights_random_activations"]
    with tempfile.TemporaryDirectory(prefix="zynq_renode_") as temp:
        temp_path = Path(temp)
        repl = temp_path / "zedboard-int6.repl"
        repl.write_text(
            'using "/opt/renode/platforms/boards/zedboard.repl"\n\n'
            f'fabric: Python.PythonPeripheral @ sysbus 0x{BASE:08x}\n'
            '    size: 0x20000\n'
            '    initable: true\n'
            f'    filename: "{ROOT / "tflm_project/mobilenet_inference/fpga_accelerator.py"}"\n'
        )
        commands = [
            'mach create "Zedboard"',
            f"machine LoadPlatformDescription @{repl}",
        ]
        commands.extend(f"sysbus WriteByte 0x{WEIGHTS + i:08x} 0x{byte:02x}" for i, byte in enumerate(packed_codes))
        commands.extend([
            f"sysbus WriteDoubleWord 0x{BASE + 0x04:08x} 0",
            f"sysbus WriteDoubleWord 0x{BASE + 0x08:08x} 0x{WEIGHTS:08x}",
            f"sysbus WriteDoubleWord 0x{BASE + 0x0c:08x} 0x{TRANSLATED:08x}",
            f"sysbus WriteDoubleWord 0x{BASE + 0x10:08x} 64",
            f"sysbus WriteDoubleWord 0x{BASE:08x} 1",
            f"sysbus ReadDoubleWord 0x{BASE + 0x18:08x}",
        ])
        commands.extend(f"sysbus ReadByte 0x{TRANSLATED + i:08x}" for i in range(64))
        for vector in vectors:
            codes = list(vector["weights_raw_int6"])
            activations = list(vector["activations_int8"])
            groups = (vector["K"] + 3) // 4
            codes.extend([0] * (groups * 4 - len(codes)))
            activations.extend([0] * (groups * 4 - len(activations)))
            packed = packed_i6(codes)
            commands.extend(f"sysbus WriteByte 0x{WEIGHTS + i:08x} 0x{byte:02x}" for i, byte in enumerate(packed))
            commands.extend(f"sysbus WriteByte 0x{ACTIVATIONS + i:08x} 0x{value & 0xff:02x}" for i, value in enumerate(activations))
            commands.extend([
                f"sysbus WriteDoubleWord 0x{BASE + 0x04:08x} 3",
                f"sysbus WriteDoubleWord 0x{BASE + 0x20:08x} 0x{WEIGHTS:08x}",
                f"sysbus WriteDoubleWord 0x{BASE + 0x24:08x} 0x{ACTIVATIONS:08x}",
                f"sysbus WriteDoubleWord 0x{BASE + 0x28:08x} {groups}",
                f"sysbus WriteDoubleWord 0x{BASE + 0x2c:08x} 0",
                f"sysbus WriteDoubleWord 0x{BASE:08x} 1",
                f"sysbus ReadDoubleWord 0x{BASE + 0x18:08x}",
                f"sysbus ReadDoubleWord 0x{BASE + 0x30:08x}",
            ])
        commands.append("quit")
        resc = temp_path / "dot.resc"
        resc.write_text("\n".join(commands) + "\n")
        run = subprocess.run(["renode", "--console", "--disable-xwt", "-P", "-1", str(resc)], capture_output=True, text=True)
    output = run.stdout + run.stderr
    if run.returncode:
        raise RuntimeError(output[:4000])
    values_read = [int(value, 16) for value in re.findall(r"^0x([0-9A-Fa-f]+)$", run.stdout, re.MULTILINE)]
    translated_expected = [(code - 64 if code & 0x20 else code) & 0xFF for code in translator_codes]
    if len(values_read) != 1 + 64 + 2 * len(vectors) or values_read[0] != 2 or values_read[1:65] != translated_expected:
        raise AssertionError({"values": values_read, "expected_status_and_codes": 65})
    vector_results = []
    cursor = 65
    for vector in vectors:
        status, result = values_read[cursor:cursor + 2]
        expected = vector["expected_acc_int32"] & 0xFFFFFFFF
        if status != 2 or result != expected:
            raise AssertionError({"workload": vector["workload"], "status": status, "result": result, "expected": expected})
        vector_results.append({"workload": vector["workload"], "K": vector["K"], "status": "PASS", "expected_accumulator": vector["expected_acc_int32"], "result": result})
        cursor += 2
    report = {
        "label": "Renode functional model; system-bus driven, not CPU timing",
        "status": "PASS",
        "platform": "ZedBoard/Zynq-7000 Renode platform description",
        "translator_raw_codes": 64,
        "translator_status": "PASS",
        "dot_product_vectors": vector_results,
        "dot_product_vector_count": len(vector_results),
        "source_vectors": "results/golden_vectors.json, pattern=model_weights_random_activations",
        "bridge_timing": "not modeled or measured",
    }
    path = ROOT / "results/zynq_renode.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
