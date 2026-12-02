#!/usr/bin/env python3
"""Host-functional Phase 3 correctness gate for every generated golden vector."""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL_DIR = ROOT / "tflm_project/benchmarks/kernels"


def pack_codes(codes: list[int]) -> bytes:
    padded = list(codes) + [0] * ((-len(codes)) % 4)
    packed = bytearray()
    for index in range(0, len(padded), 4):
        word = sum(code << (lane * 6) for lane, code in enumerate(padded[index:index + 4]))
        packed.extend(word.to_bytes(3, "little"))
    return bytes(packed)


def array(values, ctype):
    return (ctype * len(values))(*values)


def main() -> None:
    golden_path = ROOT / "results/golden_vectors.json"
    output_path = ROOT / "results/phase3_cpu_correctness.json"
    build_info_path = ROOT / "results/build_info.json"
    compiler = shutil.which("gcc")
    host_flags = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared", "-DHOST_TEST"]
    arm_compiler = shutil.which("arm-none-eabi-gcc")
    arm_objdump = shutil.which("arm-none-eabi-objdump")
    build_info = {
        "label": "Analytical",
        "host_compiler": compiler or "NOT RUN",
        "host_compiler_version": "NOT RUN",
        "host_flags": host_flags,
        "arm_compiler": arm_compiler or "NOT RUN",
        "arm_objdump": arm_objdump or "NOT RUN",
        "arm_flags": ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard", "-O2", "-Wall", "-Wextra"],
        "arm_build_status": "NOT RUN" if not arm_compiler else "NOT RUN: build command not invoked by host correctness gate",
    }
    if compiler:
        build_info["host_compiler_version"] = subprocess.run([compiler, "--version"], check=True, capture_output=True, text=True).stdout.splitlines()[0]
    build_info_path.write_text(json.dumps(build_info, indent=2) + "\n")
    if compiler is None:
        report = {"label": "Analytical", "status": "NOT RUN", "reason": "host gcc is unavailable"}
        output_path.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        raise SystemExit(0)
    sources = sorted(KERNEL_DIR.glob("*.c"))
    sources = [path for path in sources if path.name not in {"dot_i6.c", "dot_i6_pkhbt_weak_baseline.c"}]
    sources = [path for path in sources if path.name != "kernel_harness.c"]
    with tempfile.TemporaryDirectory(prefix="phase3_cpu_") as temporary:
        library_path = Path(temporary) / "libkernels.so"
        subprocess.run([compiler, *host_flags, "-I", str(KERNEL_DIR), *(str(path) for path in sources), "-o", str(library_path)], check=True)
        library = ctypes.CDLL(str(library_path))
        signed_array = ctypes.POINTER(ctypes.c_int8)
        packed_array = ctypes.POINTER(ctypes.c_uint8)
        for name in ("dot_i8", "dot_i8_prepacked"):
            function = getattr(library, name)
            function.argtypes = [signed_array, signed_array, ctypes.c_size_t]
            function.restype = ctypes.c_int32
        for name in ("dot_i6_pkhbt", "dot_i6_naive"):
            function = getattr(library, name)
            function.argtypes = [packed_array, signed_array, ctypes.c_size_t]
            function.restype = ctypes.c_int32
        unpack = library.unpack_i6_to_i8
        unpack.argtypes = [packed_array, signed_array, ctypes.c_size_t]
        unpack.restype = None
        checks = {"S0_dot_i8": 0, "S1_dot_i6_pkhbt": 0, "S1b_dot_i6_naive": 0, "S2_unpack_plus_dot_i8": 0, "S4_unpack_once_plus_dot_i8": 0}
        vectors = json.loads(golden_path.read_text())["vectors"]
        for vector in vectors:
            weights = [weight - 64 if weight & 0x20 else weight for weight in vector["weights_raw_int6"]]
            activations = vector["activations_int8"]
            count = len(weights)
            weight_array = array(weights, ctypes.c_int8)
            activation_array = array(activations, ctypes.c_int8)
            packed = array(pack_codes(vector["weights_raw_int6"]), ctypes.c_uint8)
            unpacked = array([0] * count, ctypes.c_int8)
            unpack(packed, unpacked, count)
            results = {
                "S0_dot_i8": library.dot_i8(weight_array, activation_array, count),
                "S1_dot_i6_pkhbt": library.dot_i6_pkhbt(packed, activation_array, count),
                "S1b_dot_i6_naive": library.dot_i6_naive(packed, activation_array, count),
                "S2_unpack_plus_dot_i8": library.dot_i8_prepacked(unpacked, activation_array, count),
                "S4_unpack_once_plus_dot_i8": library.dot_i8_prepacked(unpacked, activation_array, count),
            }
            expected = vector["expected_acc_int32"]
            if any(result != expected for result in results.values()):
                raise AssertionError({"vector": vector["workload"], "pattern": vector["pattern"], "expected": expected, "results": results})
            for arm in checks:
                checks[arm] += 1
    report = {"label": "Analytical", "status": "PASS", "source": str(golden_path.relative_to(ROOT)), "arms": checks}
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()