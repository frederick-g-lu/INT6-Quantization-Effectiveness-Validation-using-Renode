"""Canonical, dependency-free INT6 model-storage representation.

Raw codes are unsigned six-bit values (0..63); signed interpretation is only
performed by consumers. A group is a 24-bit little-endian word: w0 occupies
bits 5:0, w1 bits 11:6, w2 bits 17:12, and w3 bits 23:18. Byte 0 is the LSB.
A hex dump of the integer is byte2 byte1 byte0. Sign-extension is not AIMET
affine dequant (`delta * (code + offset)`).
"""
from __future__ import annotations
from typing import Iterable, Sequence

INT6_MASK = 0x3F
VALUES_PER_GROUP = 4

def validate_codes(codes: Iterable[int]) -> list[int]:
    result = list(codes)
    for index, code in enumerate(result):
        if isinstance(code, bool) or not isinstance(code, int) or not 0 <= code <= INT6_MASK:
            raise ValueError(f"INT6 code at index {index} is not an integer in [0, 63]: {code!r}")
    return result

def signed_int6(code: int) -> int:
    validate_codes([code])
    return code - 64 if code & 0x20 else code

def raw_int6(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not -32 <= value <= 31:
        raise ValueError(f"signed INT6 value must be an integer in [-32, 31]: {value!r}")
    return value & INT6_MASK

def pack_int6_values(codes: Sequence[int], *, pad: bool = False) -> bytes:
    """Pack raw codes into canonical 24-bit groups."""
    raw = validate_codes(codes)
    if len(raw) % VALUES_PER_GROUP and not pad:
        raise ValueError("INT6 code count is not divisible by four; request explicit zero padding")
    raw.extend([0] * ((-len(raw)) % VALUES_PER_GROUP))
    output = bytearray()
    for index in range(0, len(raw), VALUES_PER_GROUP):
        word = sum(raw[index + lane] << (6 * lane) for lane in range(VALUES_PER_GROUP))
        output.extend(word.to_bytes(3, "little"))
    return bytes(output)

def unpack_int6_values(data: bytes, count: int | None = None) -> list[int]:
    if len(data) % 3:
        raise ValueError(f"canonical INT6 storage requires a multiple of 3 bytes, got {len(data)}")
    raw: list[int] = []
    for index in range(0, len(data), 3):
        word = int.from_bytes(data[index:index + 3], "little")
        raw.extend((word >> (6 * lane)) & INT6_MASK for lane in range(VALUES_PER_GROUP))
    if count is not None:
        if not 0 <= count <= len(raw): raise ValueError(f"requested {count} codes from {len(raw)} stored codes")
        raw = raw[:count]
    return raw
