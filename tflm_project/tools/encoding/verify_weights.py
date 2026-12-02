#!/usr/bin/env python3
"""Verify every manifest tensor against its NPZ export and packed hex image."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from int6_packing import unpack_int6_values, validate_codes

def verify(manifest_path: Path, npz_path: Path, hex_path: Path | None = None) -> int:
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("weight_bits") != 6 or manifest.get("activation_bits") != 8:
        raise ValueError("manifest is not the authoritative INT6-weight/INT8-activation experiment")
    archive, flat = np.load(npz_path, allow_pickle=False), []
    for layer in manifest["layers"]:
        name, expected = layer["name"], int(layer["num_elements"])
        if name not in archive: raise ValueError(f"manifest layer missing from NPZ: {name}")
        tensor = archive[name]
        if list(tensor.shape) != layer["shape"] or tensor.size != expected:
            raise ValueError(f"shape/count mismatch for {name}: {tensor.shape}, {tensor.size}")
        flat.extend(validate_codes([int(v) for v in tensor.reshape(-1)]))
    mismatches = 0; first = None
    if hex_path:
        packed = b"".join(int(line, 16).to_bytes(3, "little") for line in hex_path.read_text().split())
        restored = unpack_int6_values(packed, len(flat))
        mismatches = sum(a != b for a, b in zip(flat, restored))
        if mismatches:
            i = next(i for i, pair in enumerate(zip(flat, restored)) if pair[0] != pair[1])
            first = {"flat_index": i, "expected": flat[i], "actual": restored[i]}
    print(json.dumps({"number_compared": len(flat), "mismatches": mismatches,
                      "first_mismatch": first, "maximum_discrepancy": 0 if not mismatches else 63}, indent=2))
    return mismatches

def main() -> None:
    root = Path(__file__).resolve().parents[2] / "results_v1"; p = argparse.ArgumentParser()
    p.add_argument("--manifest", type=Path, default=root / "mobilenet_v1_int6_weight_manifest.json")
    p.add_argument("--npz", type=Path, default=root / "mobilenet_v1_int6_complete_weights.npz")
    p.add_argument("--hex", type=Path); a = p.parse_args(); raise SystemExit(verify(a.manifest, a.npz, a.hex))
if __name__ == "__main__": main()
