"""
quantize_v1.py

MobileNetV1 post-training quantization using AIMET.
Sweeps INT8 and INT6 weight bitwidths with INT8 activations.
Uses timm for MobileNetV1 since torchvision does not include it.

Requirements:
    pip install timm aimet-torch
"""

import os
import json
import numpy as np
import torch
import torch.nn.functional as F
import timm
from aimet_torch.quantsim import QuantizationSimModel
from aimet_torch.qc_quantize_op import QcQuantizeWrapper
from aimet_common.defs import QuantScheme

# ── Config ────────────────────────────────────────────────────────
DEVICE     = torch.device("cuda" if torch.cuda.is_available() else "cpu")
SAVE_DIR   = "./models_v1"
LOG_DIR    = "./results_v1"
ACT_BW     = 8
BIT_WIDTHS = [8, 6]      # INT8 must be first — it is the baseline

os.makedirs(SAVE_DIR, exist_ok=True)
os.makedirs(LOG_DIR,  exist_ok=True)

# Fixed input — 224x224 ImageNet standard
dummy_input = torch.randn(1, 3, 224, 224).to(DEVICE)


# ── Model ─────────────────────────────────────────────────────────
def load_fresh_model() -> torch.nn.Module:
    """
    Load pretrained MobileNetV1 (100% width multiplier) from timm.
    mobilenetv1_100 = standard MobileNetV1 as described in Howard et al. 2017.
    Always called fresh — never reuse a sim model across bitwidth sweeps.
    """
    model = timm.create_model(
        "mobilenetv1_100",
        pretrained=True,
        num_classes=1000
    )
    model.eval()
    return model.to(DEVICE)


# ── Quantization scheme ───────────────────────────────────────────
def get_quant_scheme(bw: int) -> QuantScheme:
    return (QuantScheme.post_training_tf_enhanced
            if bw >= 4 else QuantScheme.post_training_tf)


# ── AIMET configuration ───────────────────────────────────────────
def generate_aimet_config(filepath: str) -> None:
    """
    Per-channel weight quantization, INT8 activations, biases unquantized.
    Identical configuration to the MobileNetV2 baseline for fair comparison.
    """
    config = {
        "defaults": {
            "ops": {
                "is_output_quantized": "True",
                "is_symmetric": "False"
            },
            "params": {
                "is_quantized": "True",
                "is_symmetric": "False"
            },
            "strict_symmetric": "False",
            "unsigned_symmetric": "True",
            "per_channel_quantization": "True"
        },
        "params": {
            "bias": {
                "is_quantized": "False"
            }
        },
        "op_type":    {},
        "supergroups": [],
        "model_input": {},
        "model_output": {}
    }
    with open(filepath, "w") as f:
        json.dump(config, f, indent=4)


# ── Calibration ───────────────────────────────────────────────────
def calibration_forward(sim_model: torch.nn.Module, _) -> None:
    """
    Single forward pass on dummy input.
    In production replace with ~100-500 real calibration images.
    """
    sim_model.eval()
    with torch.no_grad():
        sim_model(dummy_input)


# ── Build and calibrate QuantizationSimModel ──────────────────────
def build_sim(model: torch.nn.Module, param_bw: int) -> QuantizationSimModel:
    config_path = os.path.join(SAVE_DIR, "aimet_config.json")
    generate_aimet_config(config_path)

    sim = QuantizationSimModel(
        model             = model,
        dummy_input       = dummy_input,
        quant_scheme      = get_quant_scheme(param_bw),
        default_output_bw = ACT_BW,
        default_param_bw  = param_bw,
        config_file       = config_path,
    )
    sim.compute_encodings(
        forward_pass_callback      = calibration_forward,
        forward_pass_callback_args = None,
    )
    return sim


# ── Extract layer encodings and integer weight codes ──────────────
def get_layer_info(sim: QuantizationSimModel, param_bw: int) -> dict:
    layer_info = {}
    n_max = 2 ** param_bw - 1

    for name, module in sim.model.named_modules():
        if not isinstance(module, QcQuantizeWrapper):
            continue

        inner = module._module_to_wrap
        if not (hasattr(inner, "weight") and inner.weight is not None):
            continue

        w_fp32 = inner.weight.data.cpu().float()

        wq = module.param_quantizers.get("weight")
        if wq is None or not wq.encoding:
            continue

        encodings      = wq.encoding if isinstance(wq.encoding, list) else [wq.encoding]
        broadcast_shape = [-1] + [1] * (w_fp32.ndim - 1)
        deltas = np.array([e.delta for e in encodings]).reshape(broadcast_shape)
        mins   = np.array([e.min   for e in encodings]).reshape(broadcast_shape)

        w_numpy = w_fp32.numpy()
        q_numpy = np.clip(np.round((w_numpy - mins) / deltas), 0, n_max)
        w_recon = (q_numpy * deltas) + mins

        mae = float(np.mean(np.abs(w_numpy - w_recon)))
        mse = float(np.mean((w_numpy  - w_recon) ** 2))

        weight_enc_list = [{
            "min":    float(e.min),
            "max":    float(e.max),
            "delta":  float(e.delta),
            "offset": float(e.offset),
            "bw":     int(e.bw),
        } for e in encodings]

        act_enc = None
        if module.output_quantizers and module.output_quantizers[0].encoding:
            ae = module.output_quantizers[0].encoding
            act_enc = {
                "min":    float(ae.min),
                "max":    float(ae.max),
                "delta":  float(ae.delta),
                "offset": float(ae.offset),
                "bw":     int(ae.bw),
            }

        layer_info[name] = {
            "shape":          list(w_fp32.shape),
            "total_elements": int(w_fp32.numel()),
            "param_bw":       param_bw,
            "act_bw":         ACT_BW,
            "scheme":         get_quant_scheme(param_bw).name,
            "weight_enc":     weight_enc_list,
            "mae":            mae,
            "mse":            mse,
            "act_enc":        act_enc,
            "_q_flat":        q_numpy.flatten().astype(np.uint8),
            "_w_flat":        w_numpy.flatten(),
            "_w_recon":       w_recon.flatten(),
        }

    return layer_info


# ── Human-readable weight dump ────────────────────────────────────
def dump_weights_to_txt(layer_info: dict, filepath: str, param_bw: int) -> None:
    n_max = 2 ** param_bw - 1
    with open(filepath, "w") as f:
        f.write(f"MobileNetV1 — INT{param_bw}w / INT{ACT_BW}a quantization\n")
        f.write(f"Method : AIMET post_training_tf_enhanced (Per-Channel)\n")
        f.write(f"{'='*72}\n\n")

        for name, info in layer_info.items():
            enc   = info["weight_enc"]
            q     = info["_q_flat"]
            w     = info["_w_flat"]
            recon = info["_w_recon"]

            f.write(f"Layer         : {name}\n")
            f.write(f"Shape         : {info['shape']}  ({info['total_elements']} elements)\n")
            f.write(f"Scheme        : {info['scheme']}\n")

            if len(enc) == 1:
                f.write(f"Weight range  : [{enc[0]['min']:.8f}, {enc[0]['max']:.8f}]\n")
                f.write(f"Delta (scale) : {enc[0]['delta']:.10f}\n")
                f.write(f"Offset        : {enc[0]['offset']:.4f}\n")
            else:
                f.write(f"Weight range  : Per-channel ({len(enc)} channels)\n")
                f.write(f"  [Ch 0]      : [{enc[0]['min']:.8f}, {enc[0]['max']:.8f}]"
                        f"  delta: {enc[0]['delta']:.10f}\n")

            f.write(f"Code range    : [0, {n_max}]\n")
            f.write(f"MAE           : {info['mae']:.10f}\n")
            f.write(f"MSE           : {info['mse']:.10f}\n")

            if info["act_enc"]:
                ae = info["act_enc"]
                f.write(f"Act encoding  : min={ae['min']:.6f}  max={ae['max']:.6f}"
                        f"  delta={ae['delta']:.8f}  bw={ae['bw']}\n")

            f.write(f"\n  [INT{param_bw} codes]\n")
            for i in range(0, min(len(q), 64), 16):
                f.write("  " + "  ".join(f"{int(v):>4}" for v in q[i:i+16]) + "\n")

            f.write(f"\n{'─'*72}\n\n")

    print(f"  Weight dump → {os.path.abspath(filepath)}")


# ── Divergence metrics ────────────────────────────────────────────
def compute_divergence(ref: torch.Tensor, quant: torch.Tensor) -> dict:
    mae = torch.mean(torch.abs(ref - quant)).item()
    p   = F.softmax(ref,   dim=1)
    q   = F.softmax(quant, dim=1)
    kl  = F.kl_div(torch.log(q.clamp(min=1e-12)), p,
                   reduction="batchmean").item()
    return {"mae": mae, "kl": kl}


def theoretical_mb(model: torch.nn.Module, bw: int) -> float:
    return sum(p.numel() for p in model.parameters()) * bw / 8 / (1024 ** 2)


# ── Export ONNX ───────────────────────────────────────────────────
def export_onnx(sim: QuantizationSimModel, prefix: str) -> str:
    """
    Export the quantized model to ONNX for downstream TFLite conversion.
    opset 13 is the highest version reliably supported by onnx-tf.
    """
    onnx_path = os.path.join(SAVE_DIR, f"{prefix}.onnx")
    sim.export(
        path            = SAVE_DIR,
        filename_prefix = prefix,
        dummy_input     = dummy_input.cpu(),
    )
    print(f"  AIMET export → {os.path.abspath(SAVE_DIR)}/{prefix}.*")
    return onnx_path


# ══════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════
fp32_model = load_fresh_model()
fp32_size  = theoretical_mb(fp32_model, 32)

with torch.no_grad():
    fp32_out = fp32_model(dummy_input)

results      = {}
int8_sim_out = None

for bw in BIT_WIDTHS:
    print(f"\n{'='*68}")
    print(f"  MobileNetV1  INT{bw}w / INT{ACT_BW}a"
          f"  |  scheme: {get_quant_scheme(bw).name}")
    print(f"{'='*68}")

    prefix = f"mobilenet_v1_int{bw}w_int{ACT_BW}a_float32"

    sim = build_sim(load_fresh_model(), bw)

    with torch.no_grad():
        quant_out = sim.model(dummy_input)

    if bw == 8:
        div          = compute_divergence(fp32_out, quant_out)
        div_ref      = "FP32"
        int8_sim_out = quant_out.clone()
    else:
        div     = compute_divergence(int8_sim_out, quant_out)
        div_ref = f"INT8 baseline"

    layer_info = get_layer_info(sim, bw)

    txt_path = os.path.join(LOG_DIR, f"{prefix}_weights.txt")
    dump_weights_to_txt(layer_info, txt_path, bw)

    export_onnx(sim, prefix)

    def _serialisable(info: dict) -> dict:
        skip = {"_q_flat", "_w_flat", "_w_recon"}
        return {k: (v.tolist() if isinstance(v, np.ndarray) else v)
                for k, v in info.items() if k not in skip}

    json_path = os.path.join(LOG_DIR, f"{prefix}_layer_info.json")
    with open(json_path, "w") as f:
        json.dump({n: _serialisable(i) for n, i in layer_info.items()},
                  f, indent=2)

    results[f"int{bw}"] = {
        "theoretical_mb": theoretical_mb(load_fresh_model(), bw),
        "mae":            div["mae"],
        "kl":             div["kl"],
        "divergence_ref": div_ref,
        "n_layers":       len(layer_info),
        "scheme":         get_quant_scheme(bw).name,
    }

    print(f"\n  Theoretical size : {results[f'int{bw}']['theoretical_mb']:.2f} MB")
    print(f"  MAE vs {div_ref:<14} : {div['mae']:.6f}")
    print(f"  KL  vs {div_ref:<14} : {div['kl']:.6f}")
    print(f"  Weight layers    : {len(layer_info)}")

# ── Summary ───────────────────────────────────────────────────────
int8_mb = results["int8"]["theoretical_mb"]

print(f"\n{'='*72}")
print(f"  MOBILENETV1 QUANTIZATION SUMMARY")
print(f"  Method       : AIMET post_training_tf_enhanced")
print(f"  Activations  : fixed INT{ACT_BW}")
print(f"  Granularity  : Per-Channel")
print(f"{'='*72}")
print(f"  {'Scheme':<22} {'Size':>10} {'vs FP32':>9}"
      f" {'vs INT8':>9} {'MAE':>12} {'KL Div':>12}")
print(f"  {'─'*80}")
print(f"  {'FP32':<22} {fp32_size:>8.2f} MB {'1.00x':>9} {'─':>9}"
      f" {'─':>12} {'─':>12}")

for bw in BIT_WIDTHS:
    r       = results[f"int{bw}"]
    mb      = r["theoretical_mb"]
    vs_fp32 = fp32_size / mb
    vs_int8 = int8_mb / mb if bw != 8 else 1.0
    label   = f"INT{bw}w/INT{ACT_BW}a" + (" [BASE]" if bw == 8 else "")
    print(f"  {label:<22} {mb:>8.2f} MB {vs_fp32:>8.2f}x"
          f" {vs_int8:>8.2f}x {r['mae']:>12.6f} {r['kl']:>12.6f}")

summary_path = os.path.join(LOG_DIR, "quantization_summary_v1.json")
with open(summary_path, "w") as f:
    json.dump({
        "model":                  "MobileNetV1",
        "fp32_mb":                fp32_size,
        "act_bw":                 ACT_BW,
        "quantization_method":   "AIMET post_training_tf_enhanced",
        "granularity":            "per_channel",
        "results":                results,
    }, f, indent=2)

print(f"\n  Summary → {summary_path}")
print(f"  Models  → {os.path.abspath(SAVE_DIR)}")
print(f"  Results → {os.path.abspath(LOG_DIR)}")
