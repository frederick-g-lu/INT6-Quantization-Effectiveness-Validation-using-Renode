"""
export_v1_int6.py

Exports MobileNetV1 INT6 using AIMET for quantization,
then converts to TFLite using onnx2tf with NHWC layout enforcement.

Pipeline:
    timm MobileNetV1 (PyTorch) →
AIMET INT6 weight quantization with INT8 activations →
    ONNX export →
    onnx2tf (NHWC conversion, eliminates TRANSPOSE) →
    TFLite INT8 container with 6-bit constrained ranges →
    C header

Requirements:
    pip install timm aimet-torch onnx onnx2tf

Why onnx2tf instead of onnx-tf:
    onnx2tf performs automatic NCHW→NHWC layout conversion,
    eliminating TRANSPOSE ops that cause arena bloat.
    onnx-tf does not do this conversion.
"""

import os
import json
import sys
from pathlib import Path
import numpy as np
import torch
import timm
from aimet_common.defs import QuantScheme
from aimet_torch.quantsim import QuantizationSimModel
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "configuration"))
from project_config import configured_value

OUTPUT_DIR  = "./models_v1_int6"
TFLITE_DIR  = "./tflite_v1"
HEADER_DIR  = "./include"
INPUT_SIZE  = 96
PARAM_BW    = 6    # 6-bit weights
ACT_BW      = configured_value("model", "activation_bits")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(TFLITE_DIR, exist_ok=True)
os.makedirs(HEADER_DIR, exist_ok=True)

DEVICE      = torch.device("cuda" if torch.cuda.is_available() else "cpu")
dummy_input = torch.randn(1, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE)

PREFIX      = "mobilenet_v1_int6w_int8a_float32"


def generate_aimet_config(filepath: str) -> None:
    config = {
        "defaults": {
            "ops":    {"is_output_quantized": "True", "is_symmetric": "False"},
            "params": {"is_quantized": "True",        "is_symmetric": "False"},
            "strict_symmetric":     "False",
            "unsigned_symmetric":   "True",
            "per_channel_quantization": "True"
        },
        "params":     {"bias": {"is_quantized": "False"}},
        "op_type":    {},
        "supergroups": [],
        "model_input":  {},
        "model_output": {}
    }
    with open(filepath, "w") as f:
        json.dump(config, f, indent=4)


def calibration_forward(model, _):
    model.eval()
    with torch.no_grad():
        for _ in range(50):
            model(torch.randn(1, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE))


# ── Load MobileNetV1 0.25 from timm ──────────────────────────────
# TFLite conversion sketch only. Canonical codes come from quantize_v1.py /
# export_complete_aimet_weights.py (224 input, width 1.0). This file is not
# the weight-export authority and still loads mobilenetv1_100, not 0.25.
print("Loading MobileNetV1 width 1.0 from timm (not the canonical AIMET dump)...")
model = timm.create_model(
    "mobilenetv1_100",
    pretrained   = True,
    num_classes  = 1000,
)
model.eval().to(DEVICE)
print(f"  Parameters: {sum(p.numel() for p in model.parameters()):,}")

# ── AIMET INT6 Quantization ───────────────────────────────────────
print(f"\nApplying AIMET INT6 quantization (param_bw={PARAM_BW}, act_bw={ACT_BW})...")

config_path = os.path.join(OUTPUT_DIR, "aimet_config.json")
generate_aimet_config(config_path)

sim = QuantizationSimModel(
    model             = model,
    dummy_input       = dummy_input,
    quant_scheme      = QuantScheme.post_training_tf_enhanced,
    default_output_bw = ACT_BW,
    default_param_bw  = PARAM_BW,
    config_file       = config_path,
)

print("  Computing encodings...")
sim.compute_encodings(
    forward_pass_callback      = calibration_forward,
    forward_pass_callback_args = None,
)

# ── Export ONNX ───────────────────────────────────────────────────
print(f"\nExporting ONNX → {OUTPUT_DIR}/{PREFIX}.onnx")
sim.export(
    path            = OUTPUT_DIR,
    filename_prefix = PREFIX,
    dummy_input     = dummy_input.cpu(),
)
onnx_path = os.path.join(OUTPUT_DIR, f"{PREFIX}.onnx")
print(f"  ONNX written → {onnx_path}")

# ── Convert ONNX → TFLite via onnx2tf ────────────────────────────
# onnx2tf handles NCHW→NHWC layout conversion automatically,
# eliminating all TRANSPOSE ops that caused the 1.6MB arena bloat.
tflite_path = os.path.join(TFLITE_DIR,
                            "mobilenet_v1_int6w_int8a_float32.tflite")

print(f"\nConverting ONNX → TFLite via onnx2tf...")
print("  (NCHW→NHWC conversion eliminates TRANSPOSE ops)")

cmd = (
    f"onnx2tf "
    f"-i {onnx_path} "
    f"-o {OUTPUT_DIR}/tf_saved_model "
    f"-oiqt "
    f"-qt per-channel "
    f"-ois 1,3,{INPUT_SIZE},{INPUT_SIZE} "
    f"--non_verbose"
)
print(f"  Running: {cmd}")
ret = os.system(cmd)

if ret != 0:
    print("\nERROR: onnx2tf conversion failed.")
    print("Install with: pip install onnx2tf")
    raise SystemExit(1)

# onnx2tf writes the quantized TFLite to a known path
import glob
candidates = glob.glob(
    f"{OUTPUT_DIR}/tf_saved_model/*quantized*.tflite"
) + glob.glob(
    f"{OUTPUT_DIR}/tf_saved_model/*.tflite"
)

if not candidates:
    print("ERROR: No TFLite file found after onnx2tf conversion.")
    raise SystemExit(1)

import shutil
shutil.copy(candidates[0], tflite_path)
print(f"  TFLite → {tflite_path}  ({os.path.getsize(tflite_path)/1024:.1f} KB)")

# ── Verify ops ────────────────────────────────────────────────────
print("\nVerifying ops in converted model...")
import tensorflow as tf
interp = tf.lite.Interpreter(model_path=tflite_path)
interp.allocate_tensors()
ops = sorted(set(op["op_name"] for op in interp._get_ops_details()))
print(f"  Unique ops: {ops}")
if "TRANSPOSE" in ops:
    print("  WARNING: TRANSPOSE still present")
else:
    print("  No TRANSPOSE ops ✅")
inp = interp.get_input_details()[0]
out = interp.get_output_details()[0]
print(f"  Input  : shape={inp['shape']} dtype={inp['dtype'].__name__}")
print(f"  Output : shape={out['shape']} dtype={out['dtype'].__name__}")

# ── Generate C header ─────────────────────────────────────────────
print("\nGenerating C header...")
with open(tflite_path, "rb") as f:
    data = f.read()

header_path = os.path.join(HEADER_DIR, "model_data_v1_int6.h")
array_name  = "mobilenet_v1_int6w_int8a_float32_tflite"
len_name    = "mobilenet_v1_int6w_int8a_float32_tflite_len"

with open(header_path, "w") as f:
    guard = "MODEL_DATA_V1_INT6_H"
    f.write(f"#ifndef {guard}\n#define {guard}\n\n")
    f.write(f"#include <stdint.h>\n\n")
    f.write(f"// {os.path.basename(tflite_path)}  {len(data)} bytes\n\n")
    f.write(f"alignas(16) const uint8_t {array_name}[] = {{\n")
    for i in range(0, len(data), 16):
        chunk = data[i:i+16]
        f.write("    " + ", ".join(f"0x{b:02x}" for b in chunk) + ",\n")
    f.write(f"}};\n\nconst unsigned int {len_name} = {len(data)};\n\n")
    f.write(f"#endif  // {guard}\n")

print(f"  Header → {header_path}  ({len(data)/1024:.1f} KB)")
print("\nINT6 export complete.")
