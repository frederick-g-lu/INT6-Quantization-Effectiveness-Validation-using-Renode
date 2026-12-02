"""Renode PythonPeripheral request script for the functional FPGA model."""

try:
    from int6_to_int8 import translate_packed
except ImportError:
    def _byte_value(value):
        return value if isinstance(value, int) else ord(value)

    def translate_packed(data, count):
        output = []
        for index in range(count):
            word_start = (index // 4) * 3
            packed_word = _byte_value(data[word_start]) | (_byte_value(data[word_start + 1]) << 8) | (_byte_value(data[word_start + 2]) << 16)
            code = (packed_word >> ((index % 4) * 6)) & 0x3F
            value = code - 64 if code & 0x20 else code
            output.append(value & 0xFF)
        return output

if request.IsInit:
    regs = {
        0x00: 0,
        0x04: 0,
        0x08: 0,
        0x0C: 0,
        0x10: 0,
        0x14: 0,
        0x18: 0,
        0x20: 0,
        0x24: 0,
        0x28: 0,
        0x2C: 0,
        0x30: 0,
        0x34: 0,
        0x38: 0,
        0x3C: 0,
    }


def _signed(value, bits):
    sign = 1 << (bits - 1)
    return value - (1 << bits) if value & sign else value


def _dot_product():
    bus = self.GetMachine().SystemBus
    accumulator = _signed(regs[0x2C], 32)
    for group in range(regs[0x28]):
        packed = 0
        for byte in range(3):
            regs[0x34] += 1
            packed |= bus.ReadByte(regs[0x20] + group * 3 + byte) << (byte * 8)
        for lane in range(4):
            regs[0x34] += 1
            weight = _signed((packed >> (lane * 6)) & 0x3F, 6)
            activation = _signed(bus.ReadByte(regs[0x24] + group * 4 + lane), 8)
            accumulator += weight * activation
    regs[0x30] = accumulator & 0xFFFFFFFF
    regs[0x14] = regs[0x28]
    regs[0x18] = 2
    regs[0x00] = 0


def _translate_int6_to_int8():
    """Model S2: read packed INT6 bytes and write sign-extended INT8 bytes."""
    bus = self.GetMachine().SystemBus
    count = regs[0x10]
    packed_bytes = bytes([bus.ReadByte(regs[0x08] + index) for index in range(((count + 3) // 4) * 3)])
    translated = translate_packed(packed_bytes, count)
    for index, value in enumerate(translated):
        bus.WriteByte(regs[0x0C] + index, value)
        regs[0x38] += 1
    regs[0x14] = (count + 3) // 4
    regs[0x18] = 2
    regs[0x00] = 0


if request.IsWrite:
    offset = request.Offset & 0xFFFFFFFF
    if offset == 0x04 and regs[0x18] != 1:
        regs[0x34] = 0
        regs[0x38] = 0
        regs[0x3C] = 0
    if offset in regs:
        regs[offset] = request.Value & 0xFFFFFFFF
    if offset == 0x00 and request.Value == 1:
        regs[0x18] = 1
        if regs[0x04] == 0:
            _translate_int6_to_int8()
        elif regs[0x04] == 3:
            _dot_product()
        else:
            regs[0x18] = 3
        regs[0x00] = 0
elif request.IsRead:
    if (request.Offset & 0xFFFFFFFF) == 0x18:
        regs[0x3C] += 1
    request.Value = regs.get(request.Offset & 0xFFFFFFFF, 0)
