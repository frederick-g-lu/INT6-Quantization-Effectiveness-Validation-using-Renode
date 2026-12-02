#!/usr/bin/env python3
"""Generate canonical 24-bit weights.hex from complete AIMET code tensors.

Never accepts the sampled human-readable report. Manifest traversal order is
memory order.  One six-hex-digit word has w0[5:0], w1[11:6], w2[17:12],
w3[23:18]; word N maps to flattened elements 4*N through 4*N+3.
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from int6_packing import pack_int6_values, unpack_int6_values, validate_codes

def load_complete(manifest_path: Path, npz_path: Path):
    manifest = json.loads(manifest_path.read_text())
    needed = {"model", "weight_bits", "activation_bits", "quantization_scheme", "granularity", "layers"}
    missing = needed - manifest.keys()
    if missing or manifest["weight_bits"] != 6 or manifest["activation_bits"] != 8:
        raise ValueError(f"invalid INT6W/INT8A manifest; missing={sorted(missing)}")
    archive = np.load(npz_path, allow_pickle=False); flat = []; mapping = []
    for index, layer in enumerate(manifest["layers"]):
        for key in ("name", "shape", "num_elements", "flatten_order", "encoding_count", "encoding_metadata"):
            if key not in layer: raise ValueError(f"layer {index} lacks {key}")
        name = layer["name"]
        if name not in archive: raise ValueError(f"NPZ lacks layer {name!r}")
        tensor = archive[name]
        if list(tensor.shape) != layer["shape"] or tensor.size != layer["num_elements"]:
            raise ValueError(f"metadata mismatch for {name}: tensor={tensor.shape}/{tensor.size}")
        values = validate_codes([int(v) for v in tensor.reshape(-1, order="C")])
        start = len(flat); flat.extend(values)
        mapping.append({"layer_index": index, "name": name, "first_code_index": start,
                        "num_elements": len(values), "first_hex_word": start // 4})
    if not flat: raise ValueError("empty complete export")
    return flat, mapping

def main() -> None:
    project = Path(__file__).resolve().parents[2]
    root = project / "results_v1"; parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=root / "mobilenet_v1_int6_weight_manifest.json")
    parser.add_argument("--npz", type=Path, default=root / "mobilenet_v1_int6_complete_weights.npz")
    parser.add_argument("--output", type=Path, default=project / "models_v1_int6" / "weights.hex")
    parser.add_argument("--summary", type=Path, default=root / "mobilenet_v1_int6_weights_hex_summary.json")
    parser.add_argument("--format", type=int, default=24, choices=(24, 12),
                        help="24 is the only canonical hardware format. 12 is a non-default conversion of the same codes and must not be mixed with weights.hex consumers.")
    args = parser.parse_args(); codes, mapping = load_complete(args.manifest, args.npz)
    if args.format == 24:
        padding = (-len(codes)) % 4; packed = pack_int6_values(codes, pad=True)
        lines = [f"{int.from_bytes(packed[i:i + 3], 'little'):06X}" for i in range(0, len(packed), 3)]
        if unpack_int6_values(packed, len(codes)) != codes: raise AssertionError("24-bit round trip failed")
    else:
        padding = (-len(codes)) % 2; padded = codes + [0] * padding
        lines = [f"{padded[i] | (padded[i + 1] << 6):03X}" for i in range(0, len(padded), 2)]
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text("\n".join(lines) + "\n")
    summary = {"canonical_hardware_format": "24-bit word w0[5:0], w1[11:6], w2[17:12], w3[23:18]; byte 0 is the LSB; hex line is byte2 byte1 byte0",
      "selected_format_bits": args.format, "number_of_quantized_layers": len(mapping), "total_int6_codes": len(codes),
      "total_packed_bytes": (len(codes) * 6 + 7) // 8, "total_hex_words": len(lines), "padding_codes": padding,
      "padding_bits": padding * 6, "sha256_raw_codes": hashlib.sha256(bytes(codes)).hexdigest(), "word_mapping": mapping}
    args.summary.parent.mkdir(parents=True, exist_ok=True); args.summary.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
if __name__ == "__main__": main()
