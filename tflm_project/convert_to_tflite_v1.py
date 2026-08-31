"""
convert_to_tflite_v1.py

Converts AIMET-exported ONNX models to fully quantized TFLite flatbuffers.

Pipeline:
    ONNX → TensorFlow SavedModel → TFLite (INT8 full quantization)

Requirements:
    pip install onnx onnx-tf tensorflow
"""

import os
import sys
import numpy as np

MODELS_DIR = "./models_v1"
OUTPUT_DIR = "./tflite_v1"
os.makedirs(OUTPUT_DIR, exist_ok=True)

VARIANTS = [
    {
        "onnx":   "mobilenet_v1_int8w_int8a_float32.onnx",
        "output": "mobilenet_v1_int8w_int8a_float32.tflite",
        "label":  "INT8w/INT8a",
    },
    {
        "onnx":   "mobilenet_v1_int6w_int8a_float32.onnx",
        "output": "mobilenet_v1_int6w_int8a_float32.tflite",
        "label":  "INT6w/INT8a",
    },
]


def representative_dataset():
    """
    Calibration dataset for TFLite full integer quantization.
    Replace with real ImageNet calibration samples in production.
    Using 100 random samples here for Renode validation purposes.
    """
    for _ in range(100):
        yield [np.random.randn(1, 3, 224, 224).astype(np.float32)]


def convert_onnx_to_tflite(onnx_path: str, tflite_path: str, label: str) -> None:
    print(f"\n[{label}] Converting {os.path.basename(onnx_path)}")

    # Step 1: ONNX → TF SavedModel
    import onnx
    from onnx_tf.backend import prepare

    onnx_model = onnx.load(onnx_path)

    # --- START OF SANITIZATION PATCH ---
    # onnx_tf crashes if tensor names contain periods. We must sanitize them in memory.
    for init in onnx_model.graph.initializer:
        init.name = init.name.replace('.', '_')
    for val in onnx_model.graph.input:
        val.name = val.name.replace('.', '_')
    for val in onnx_model.graph.output:
        val.name = val.name.replace('.', '_')
    for node in onnx_model.graph.node:
        for i, name in enumerate(node.input):
            node.input[i] = name.replace('.', '_')
        for i, name in enumerate(node.output):
            node.output[i] = name.replace('.', '_')
        node.name = node.name.replace('.', '_')
    # --- END OF SANITIZATION PATCH ---

    tf_rep = prepare(onnx_model)
    saved_model = onnx_path.replace(".onnx", "_saved_model")
    tf_rep.export_graph(saved_model)
    print(f"  SavedModel → {saved_model}")

    # Step 2: TF SavedModel → TFLite with full INT8 quantization
    import tensorflow as tf

    converter = tf.lite.TFLiteConverter.from_saved_model(saved_model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative_dataset
    converter.target_spec.supported_ops = [
        tf.lite.OpsSet.TFLITE_BUILTINS_INT8
    ]
    converter.inference_input_type  = tf.int8
    converter.inference_output_type = tf.int8

    tflite_model = converter.convert()

    with open(tflite_path, "wb") as f:
        f.write(tflite_model)

    size_kb = len(tflite_model) / 1024
    print(f"  TFLite      → {tflite_path}  ({size_kb:.1f} KB)")


for variant in VARIANTS:
    onnx_path   = os.path.join(MODELS_DIR, variant["onnx"])
    tflite_path = os.path.join(OUTPUT_DIR, variant["output"])

    if not os.path.exists(onnx_path):
        print(f"[SKIP] {onnx_path} not found — run quantize_v1.py first")
        continue

    convert_onnx_to_tflite(onnx_path, tflite_path, variant["label"])

print("\nConversion complete.")
print(f"TFLite models → {os.path.abspath(OUTPUT_DIR)}")
