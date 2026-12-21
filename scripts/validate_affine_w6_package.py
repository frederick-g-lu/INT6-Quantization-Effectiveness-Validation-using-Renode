import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "tflm_project/results_v1/task_qat_w4_w6_w8"
RESULT_PATH = RESULTS / "task_qat_w4_w6_w8_results.json"
RUN_MANIFEST_PATH = RESULTS / "task_qat_run_manifest.json"
MODEL_MANIFEST_PATH = RESULTS / "mobilenetv1_imagenette_w6a8_manifest.json"
OUTPUT_PATH = RESULTS / "affine_w6a8_runtime_metadata.json"
REPORT_PATH = ROOT / "results/affine_w6_package_validation.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unpack_codes(packed, count, bits):
    output = np.empty(count, dtype=np.uint8)
    accumulator = 0
    accumulator_bits = 0
    position = 0
    mask = (1 << bits) - 1
    for index in range(count):
        while accumulator_bits < bits:
            accumulator |= packed[position] << accumulator_bits
            accumulator_bits += 8
            position += 1
        output[index] = accumulator & mask
        accumulator >>= bits
        accumulator_bits -= bits
    return output


def activation_parameters(ranges):
    result = {}
    for name, pair in ranges.items():
        low, high = map(float, pair)
        scale = max((high - low) / 255.0, 1e-12)
        zero_point = min(255, max(0, round(-low / scale)))
        result[name] = {
            "scale": scale,
            "zero_point": zero_point,
            "minimum": low,
            "maximum": high,
        }
    return result


def main():
    results = json.loads(RESULT_PATH.read_text())
    run_manifest = json.loads(RUN_MANIFEST_PATH.read_text())
    model_manifest = json.loads(MODEL_MANIFEST_PATH.read_text())
    result_row = next(row for row in results["results"] if row["weight_bits"] == 6)
    if result_row["run_manifest_sha256"] != digest(RUN_MANIFEST_PATH):
        raise ValueError("QAT run manifest hash does not match the model result")
    codes_path = RESULTS / model_manifest["codes"]
    packed_path = RESULTS / model_manifest["packed_weights"]
    packed = packed_path.read_bytes()
    arrays = np.load(codes_path)
    layer_rows = []
    layer_code_count = 0
    mismatch_count = 0
    for layer in model_manifest["layers"]:
        name = layer["name"]
        codes = arrays[name].astype(np.uint8, copy=False)
        expected_shape = tuple(layer["shape"])
        if codes.shape != expected_shape or codes.size != layer["count"]:
            raise ValueError(f"shape or element count mismatch in {name}")
        if codes.size and (int(codes.min()) < 0 or int(codes.max()) > 63):
            raise ValueError(f"W6 code outside 0..63 in {name}")
        offset = layer["packed_offset"]
        length = layer["packed_bytes"]
        unpacked = unpack_codes(packed[offset:offset + length], codes.size, 6)
        mismatch_count += int(np.count_nonzero(unpacked != codes.reshape(-1)))
        output_channels = expected_shape[0]
        if len(layer["scales"]) != output_channels or len(layer["zero_points"]) != output_channels:
            raise ValueError(f"per-output-channel metadata length mismatch in {name}")
        if any(int(value) < 0 or int(value) > 63 for value in layer["zero_points"]):
            raise ValueError(f"weight zero point outside 0..63 in {name}")
        layer_rows.append({
            "name": name,
            "shape": list(expected_shape),
            "packed_offset": offset,
            "packed_bytes": length,
            "weight_scales": layer["scales"],
            "weight_zero_points": [int(value) for value in layer["zero_points"]],
        })
        layer_code_count += codes.size
    if mismatch_count:
        raise ValueError(f"packed W6 stream mismatches={mismatch_count}")
    activation_quantization = activation_parameters(run_manifest["activation_ranges_from_calibration"])
    metadata = {
        "format": "affine W6A8 operands for centered integer MAC",
        "weight_code_format": "unsigned 6-bit affine codes, packed least-significant-bit first; four sequential codes occupy 24 bits",
        "activation_code_format": "unsigned 8-bit affine codes",
        "mac_contract": "acc += (weight_code - weight_zero_point) * (activation_code - activation_zero_point)",
        "real_multiplier_per_output_channel": "weight_scale[output_channel] * activation_scale[input_tensor_boundary]",
        "weight_file": model_manifest["packed_weights"],
        "weight_file_sha256": digest(packed_path),
        "codes_file": model_manifest["codes"],
        "codes_file_sha256": digest(codes_path),
        "weight_bits": 6,
        "activation_bits": 8,
        "quantized_weight_layer_count": len(layer_rows),
        "weight_code_count": layer_code_count,
        "packed_code_mismatches": mismatch_count,
        "weight_layers": layer_rows,
        "activation_boundaries": activation_quantization,
        "limitations": [
            "This metadata and MAC primitive implement affine operand centering for integer dot products.",
            "Bias addition, per-channel requantization, activation operators, layer scheduling, and complete-network equivalence remain outside this RTL block.",
        ],
    }
    OUTPUT_PATH.write_text(json.dumps(metadata, indent=2) + "\n")
    report = {
        "status": "PASS",
        "model": "task-specific ten-class MobileNetV1 W6A8 QAT export",
        "accuracy_after_pack_roundtrip": result_row["qat_test_top1_after_pack_roundtrip"],
        "packed_weight_bytes": model_manifest["packed_weight_bytes"],
        "weight_layers_checked": len(layer_rows),
        "weight_codes_checked": layer_code_count,
        "packed_code_mismatches": mismatch_count,
        "activation_boundaries_checked": len(activation_quantization),
        "runtime_metadata": str(OUTPUT_PATH.relative_to(ROOT)),
        "runtime_metadata_sha256": digest(OUTPUT_PATH),
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
