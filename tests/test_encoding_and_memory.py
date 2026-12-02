#!/usr/bin/env python3
"""Manifest-backed checks for encoding mode, packing endianness, and device fit."""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1] / "tflm_project"
sys.path.insert(0, str(PROJECT / "tools/encoding"))
from analyze_encoding_and_memory import (
    INT6_WEIGHT_BYTES,
    EOS_S3_SRAM_BYTES,
    QUICKFEATHER_FLASH_BYTES,
    SYMMETRIC_INT6_OFFSET,
    analyze_manifest,
    bitpacked_weight_bytes,
    classify_layer,
    memory_report,
)
from int6_packing import pack_int6_values, raw_int6, signed_int6, unpack_int6_values


def unpack_canonical_c(packed: bytes, n_weights: int) -> list[int]:
    """Byte-level extract matching the corrected int6_to_int8_translator.h."""
    out = []
    for g in range(n_weights // 4):
        b0, b1, b2 = packed[g * 3:g * 3 + 3]
        v0 = b0 & 0x3F
        v1 = ((b0 >> 6) & 0x03) | ((b1 & 0x0F) << 2)
        v2 = ((b1 >> 4) & 0x0F) | ((b2 & 0x03) << 4)
        v3 = (b2 >> 2) & 0x3F
        out.extend([v0, v1, v2, v3])
    return out[:n_weights]


def test_endianness_and_c_unpack():
    codes = [0, 1, 2, 3]
    packed = pack_int6_values(codes)
    assert packed.hex() == "40200c"
    assert unpack_int6_values(packed, 4) == codes
    assert unpack_canonical_c(packed, 4) == codes
    word = int.from_bytes(packed, "little")
    assert f"{word:06X}" == "0C2040"
    for code in range(64):
        assert raw_int6(signed_int6(code)) == code
        group = [code, (code + 1) & 63, (code + 2) & 63, (code + 3) & 63]
        blob = pack_int6_values(group)
        assert unpack_canonical_c(blob, 4) == group


def test_signed_mapping_example():
    assert signed_int6(53) == -11


def test_packed_storage_tradeoff():
    weight_count = 4_209_088
    w4 = bitpacked_weight_bytes(weight_count, 4)
    w6 = bitpacked_weight_bytes(weight_count, 6)
    w8 = bitpacked_weight_bytes(weight_count, 8)

    assert (w4, w6, w8) == (2_104_544, 3_156_816, 4_209_088)
    assert w4 * 2 == w8
    assert w6 * 4 == w8 * 3
    assert bitpacked_weight_bytes(2, 4) == 1
    assert bitpacked_weight_bytes(3, 4) == 2
    assert bitpacked_weight_bytes(4, 6) == 3
    assert w4 > 2 * 1024 * 1024


def test_manifest_asymmetric():
    manifest = json.loads((PROJECT / "results_v1" / "mobilenet_v1_int6_weight_manifest.json").read_text())
    info = analyze_manifest(manifest)
    assert info["channels"] == 11944
    assert info["channels_with_offset_minus_32"] == 508
    assert info["fraction_offset_minus_32"] < 0.05
    assert info["offset_min"] == -63.0
    assert info["offset_max"] == 0.0
    by = info["by_kind"]
    assert by["stem"]["dot_product_terms"] == [27]
    assert by["depthwise"]["dot_product_terms"] == [9]
    assert by["pointwise"]["dot_product_terms"] == [32, 64, 128, 256, 512, 1024]
    assert by["fc"]["dot_product_terms"] == [1024]
    assert sum(layer["num_elements"] for layer in info["layers"]) == 4_209_088
    ch0 = next(e for e in manifest["layers"][0]["encoding_metadata"] if e["channel"] == 0)
    assert ch0["offset"] != SYMMETRIC_INT6_OFFSET
    unsigned = 53
    assert signed_int6(unsigned) != unsigned + ch0["offset"]
    assert classify_layer("blocks.0.0.conv_dw", [32, 1, 3, 3]) == ("depthwise", 9)
    num_weights = sum(layer["num_elements"] for layer in info["layers"])
    mem = memory_report(num_weights)
    assert mem["int6_weight_bytes"] == INT6_WEIGHT_BYTES
    assert mem["packed_weight_bytes_by_bits"] == {
        "4": 2_104_544,
        "6": INT6_WEIGHT_BYTES,
        "8": 4_209_088,
    }
    assert not mem["fits_eos_s3_sram"]
    assert not mem["fits_quickfeather_flash"]
    assert INT6_WEIGHT_BYTES > EOS_S3_SRAM_BYTES
    assert INT6_WEIGHT_BYTES > QUICKFEATHER_FLASH_BYTES


def main():
    test_endianness_and_c_unpack()
    test_signed_mapping_example()
    test_packed_storage_tradeoff()
    test_manifest_asymmetric()
    print("PASS: packing, W4/W6/W8 storage, asymmetric offsets, memory non-fit")


if __name__ == "__main__":
    main()
