"""Dependency-free canonical packed INT6 to signed INT8 translation."""


def translate_packed(data: bytes, count: int) -> bytes:
    if count < 0 or len(data) < (count * 6 + 7) // 8:
        raise ValueError("packed input is shorter than requested INT6 count")
    output = bytearray()
    for index in range(count):
        word_start = (index // 4) * 3
        packed_word = int.from_bytes(data[word_start:word_start + 3], "little")
        code = (packed_word >> ((index % 4) * 6)) & 0x3F
        signed_value = code - 64 if code & 0x20 else code
        output.append(signed_value & 0xFF)
    return bytes(output)