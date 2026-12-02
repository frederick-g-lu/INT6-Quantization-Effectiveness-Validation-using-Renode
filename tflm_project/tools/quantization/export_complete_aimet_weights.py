#!/usr/bin/env python3
"""Export complete raw INT6 codes from the archived AIMET MobileNetV1 model.

This intentionally loads the local model and AIMET encoding artifact; it never
downloads pretrained weights and never derives codes with NumPy rounding.
"""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import torch
from aimet_common import libpymo
from aimet_common.defs import QuantScheme
from aimet_torch.qc_quantize_op import QcQuantizeWrapper
from aimet_torch.quantsim import QuantizationSimModel

ROOT = Path(__file__).resolve().parents[2]

def build_sim(model_path: Path, encodings: Path, config: Path, input_size: int) -> QuantizationSimModel:
    model = torch.load(model_path, map_location="cpu").eval()
    dummy = torch.zeros(1, 3, input_size, input_size)
    sim = QuantizationSimModel(model, dummy, quant_scheme=QuantScheme.post_training_tf_enhanced,
                               default_output_bw=8, default_param_bw=6, config_file=str(config))
    sim.load_encodings(str(encodings), strict=False)
    return sim

def export(sim: QuantizationSimModel, npz_path: Path, manifest_path: Path) -> None:
    arrays, layers = {}, []
    raw_stream = bytearray()
    for name, module in sim.model.named_modules():
        if not isinstance(module, QcQuantizeWrapper): continue
        inner = module._module_to_wrap
        if not hasattr(inner, "weight") or inner.weight is None: continue
        quantizer = module.param_quantizers.get("weight")
        if quantizer is None or not quantizer.encoding: raise RuntimeError(f"missing AIMET encoding: {name}")
        integer = quantizer.quantize(inner.weight.detach(), libpymo.RoundingMode.ROUND_NEAREST).cpu().numpy()
        if not np.all(integer == np.floor(integer)): raise RuntimeError(f"non-integer AIMET output: {name}")
        integer = integer.astype(np.int16)
        if np.any(integer < -32) or np.any(integer > 31): raise RuntimeError(f"INT6 range violation: {name}")
        raw = (integer & 0x3f).astype(np.uint8)  # exact two's-complement bit pattern
        encs = quantizer.encoding if isinstance(quantizer.encoding, list) else [quantizer.encoding]
        metadata = [{"channel": i, "min": float(e.min), "max": float(e.max), "delta": float(e.delta),
                     "offset": float(e.offset), "bitwidth": int(e.bw)} for i, e in enumerate(encs)]
        arrays[name] = raw; raw_stream.extend(raw.reshape(-1).tolist())
        layers.append({"name": name, "shape": list(raw.shape), "num_elements": int(raw.size),
                       "flatten_order": "C / PyTorch tensor traversal", "encoding_count": len(metadata),
                       "encoding_metadata": metadata})
    if not layers: raise RuntimeError("AIMET traversal found no quantized weight tensors")
    npz_path.parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(npz_path, **arrays)
    manifest = {"model": "MobileNetV1", "weight_bits": 6, "activation_bits": 8,
      "quantization_scheme": "post_training_tf_enhanced", "granularity": "per_channel",
      "weight_param_is_symmetric": False,
      "integer_storage": "6-bit two's-complement bit pattern of AIMET quantize() signed integers in [-32, 31]",
      "affine_dequant": "real = delta * (unsigned_code + offset); offset is per-channel and is not generally -32",
      "hardware_dot_product": "uses sign_extend(unsigned_code); that is not the affine integer unless separately proven",
      "source": "AIMET quantizer.quantize() on archived local model and archived encodings",
      "tensor_layout_scope": "PyTorch/AIMET; no claim of TFLite physical layout equivalence",
      "raw_code_sha256": hashlib.sha256(raw_stream).hexdigest(), "layers": layers}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"layers": len(layers), "codes": len(raw_stream), "npz": str(npz_path), "manifest": str(manifest_path)}, indent=2))

def main() -> None:
    p = argparse.ArgumentParser(); results = ROOT / "results_v1"; models = ROOT / "models_v1"
    p.add_argument("--model", type=Path, default=models / "mobilenet_v1_int6w_int8a_float32.pth")
    p.add_argument("--encodings", type=Path, default=models / "mobilenet_v1_int6w_int8a_float32_torch.encodings")
    p.add_argument("--config", type=Path, default=models / "aimet_config.json")
    p.add_argument("--input-size", type=int, default=224)
    p.add_argument("--npz", type=Path, default=results / "mobilenet_v1_int6_complete_weights.npz")
    p.add_argument("--manifest", type=Path, default=results / "mobilenet_v1_int6_weight_manifest.json")
    a = p.parse_args()
    for path in (a.model, a.encodings, a.config):
        if not path.is_file(): raise FileNotFoundError(path)
    export(build_sim(a.model, a.encodings, a.config, a.input_size), a.npz, a.manifest)
if __name__ == "__main__": main()
