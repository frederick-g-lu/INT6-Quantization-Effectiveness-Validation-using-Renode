"""
export_v1_int8.py

Exports MobileNetV1 INT8 from TF Keras.
Uses alpha=0.25 at 224x224 with pretrained ImageNet weights.
alpha=0.25 reduces channels to 25% — arena fits in EOS S3 SRAM.
"""

import os
import numpy as np
import tensorflow as tf

OUTPUT_DIR = "./tflite_v1"
HEADER_DIR = "./include"
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(HEADER_DIR, exist_ok=True)

ALPHA = 0.25

print(f"TensorFlow version: {tf.__version__}")
print(f"Input: 224x224x3  Alpha: {ALPHA}")


def representative_dataset():
    for _ in range(100):
        yield [np.random.uniform(0.0, 1.0,
               (1, 224, 224, 3)).astype(np.float32)]


def verify_and_print_ops(tflite_path: str) -> list:
    interp = tf.lite.Interpreter(model_path=tflite_path)
    interp.allocate_tensors()
    ops = sorted(set(op["op_name"] for op in interp._get_ops_details()))
    print(f"\n  Unique ops ({len(ops)}):")
    for op in ops:
        print(f"    {op}")
    if "TRANSPOSE" in ops:
        print("  WARNING: TRANSPOSE present")
    else:
        print("  No TRANSPOSE ops ✅")
    if "DELEGATE" in ops:
        print("  WARNING: DELEGATE present — not TFLM compatible")
    else:
        print("  No DELEGATE ops ✅")
    inp = interp.get_input_details()[0]
    out = interp.get_output_details()[0]
    print(f"  Input  : shape={inp['shape']} dtype={inp['dtype'].__name__}")
    print(f"  Output : shape={out['shape']} dtype={out['dtype'].__name__}")
    return ops


def to_header(tflite_path: str, header_path: str,
              array_name: str, len_name: str) -> None:
    with open(tflite_path, "rb") as f:
        data = f.read()
    with open(header_path, "w") as f:
        guard = os.path.basename(header_path).upper().replace(".", "_")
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


# ── Build model ───────────────────────────────────────────────────
print("\nBuilding MobileNetV1 alpha=0.25 (Keras native NHWC)...")
model = tf.keras.applications.MobileNet(
    input_shape = (224, 224, 3),
    alpha        = ALPHA,
    weights      = "imagenet",
    include_top  = True,
    classes      = 1000,
)
model.trainable = False
print(f"  Parameters: {model.count_params():,}")

# ── Convert ───────────────────────────────────────────────────────
print("\nConverting to INT8 TFLite...")
converter = tf.lite.TFLiteConverter.from_keras_model(model)
converter.optimizations             = [tf.lite.Optimize.DEFAULT]
converter.representative_dataset    = representative_dataset
converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
converter.inference_input_type      = tf.int8
converter.inference_output_type     = tf.int8

tflite_model = converter.convert()

out_path = os.path.join(OUTPUT_DIR,
                        "mobilenet_v1_int8w_int8a_float32.tflite")
with open(out_path, "wb") as f:
    f.write(tflite_model)
print(f"  Written → {out_path}  ({len(tflite_model)/1024:.1f} KB)")

# ── Verify ────────────────────────────────────────────────────────
ops = verify_and_print_ops(out_path)

# ── Header ────────────────────────────────────────────────────────
to_header(
    out_path,
    os.path.join(HEADER_DIR, "model_data_v1_int8.h"),
    "mobilenet_v1_int8w_int8a_float32_tflite",
    "mobilenet_v1_int8w_int8a_float32_tflite_len",
)

print(f"\nINT8 export complete.")
print(f"Ops for resolver: {ops}")
