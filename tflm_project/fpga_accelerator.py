"""
fpga_accelerator.py

Renode Python peripheral simulating an FPGA fabric accelerator
connected to the EOS S3 via the Flexible Fusion Engine (FFE) bus.

Memory map (base address: 0x40040000 — FFE_DM0 region):
  0x00: CTRL     — write 1 to start, read 1 when done
  0x04: OP_TYPE  — 0=INT6_TO_INT8, 1=MATMUL_INT8, 2=ADD_INT8
  0x08: SRC_ADDR — source address in SRAM
  0x0C: DST_ADDR — destination address in SRAM
  0x10: N_ELEM   — number of elements to process
  0x14: CYCLES   — read: how many cycles the FPGA used (for comparison)
  0x18: STATUS   — 0=idle, 1=busy, 2=done, 3=error

FPGA speedup factors (empirical estimates for fabric implementation):
  INT6→INT8 translation : 8x vs software (parallel bit extraction)
  Matrix multiply INT8  : 16x vs software (systolic array)
  Vector add INT8       : 4x vs software  (SIMD parallel add)
"""

from Antmicro.Renode.Peripherals.Bus import IBytePeripheral
from Antmicro.Renode.Core.Structure.Registers import (
    ByteRegisterCollection,
    ByteRegister,
)
import clr

class FPGAAccelerator:

    # Speedup multipliers vs Cortex-M4F software reference kernels
    SPEEDUP_INT6_TO_INT8 = 8
    SPEEDUP_MATMUL       = 16
    SPEEDUP_ADD          = 4

    OP_INT6_TO_INT8 = 0
    OP_MATMUL_INT8  = 1
    OP_ADD_INT8     = 2

    def __init__(self, machine):
        self.machine = machine
        self.ctrl     = 0
        self.op_type  = 0
        self.src_addr = 0
        self.dst_addr = 0
        self.n_elem   = 0
        self.cycles   = 0
        self.status   = 0   # 0=idle

    def ReadDoubleWord(self, offset):
        if   offset == 0x00: return self.ctrl
        elif offset == 0x04: return self.op_type
        elif offset == 0x08: return self.src_addr
        elif offset == 0x0C: return self.dst_addr
        elif offset == 0x10: return self.n_elem
        elif offset == 0x14: return self.cycles
        elif offset == 0x18: return self.status
        return 0

    def WriteDoubleWord(self, offset, value):
        if   offset == 0x00:
            self.ctrl = value
            if value == 1:
                self._execute_operation()
        elif offset == 0x04: self.op_type  = value
        elif offset == 0x08: self.src_addr = value
        elif offset == 0x0C: self.dst_addr = value
        elif offset == 0x10: self.n_elem   = value

    def _execute_operation(self):
        """
        Simulate FPGA operation.
        Reads from src_addr in SRAM, processes, writes to dst_addr.
        Reports simulated cycle count based on speedup factor.
        """
        self.status = 1  # busy

        bus = self.machine.SystemBus

        if self.op_type == self.OP_INT6_TO_INT8:
            self._translate_int6_to_int8(bus)
            # FPGA: 1 cycle per 4 weights (parallel extraction)
            # Software: ~4 cycles per weight = 16 cycles per 4 weights
            # Speedup: 8x reported in cycle count
            sw_cycles = self.n_elem * 4
            self.cycles = sw_cycles // self.SPEEDUP_INT6_TO_INT8

        elif self.op_type == self.OP_MATMUL_INT8:
            self._matmul_int8(bus)
            sw_cycles = self.n_elem * 4   # ~4 cycles/MAC on M4F
            self.cycles = sw_cycles // self.SPEEDUP_MATMUL

        elif self.op_type == self.OP_ADD_INT8:
            self._add_int8(bus)
            sw_cycles = self.n_elem * 2
            self.cycles = sw_cycles // self.SPEEDUP_ADD

        self.status = 2  # done
        self.ctrl   = 0

    def _translate_int6_to_int8(self, bus):
        """
        Unpack INT6 values from src_addr to INT8 at dst_addr.
        Reads (n_elem * 6 / 8) bytes, writes n_elem bytes.
        """
        n_bytes_in  = (self.n_elem * 6 + 7) // 8
        packed      = [bus.ReadByte(self.src_addr + i)
                       for i in range(n_bytes_in)]
        out         = []
        i           = 0
        written     = 0

        while written < self.n_elem and i + 2 < len(packed):
            b0, b1, b2 = packed[i], packed[i+1], packed[i+2]
            vals = [
                (b0 >> 2) & 0x3F,
                ((b0 & 0x03) << 4) | (b1 >> 4),
                ((b1 & 0x0F) << 2) | (b2 >> 6),
                b2 & 0x3F,
            ]
            for v in vals:
                if written >= self.n_elem:
                    break
                # Sign extend 6-bit to 8-bit
                if v & 0x20:
                    v = v | 0xC0
                if v > 127:
                    v -= 256
                bus.WriteByte(self.dst_addr + written,
                              v if v >= 0 else v + 256)
                written += 1
            i += 3

    def _matmul_int8(self, bus):
        """
        Element-wise multiply: dst[i] = src[i] * src[i + n_elem]
        Simulates a systolic array MAC operation.
        """
        for i in range(self.n_elem):
            a = bus.ReadByte(self.src_addr + i)
            b = bus.ReadByte(self.src_addr + self.n_elem + i)
            if a > 127: a -= 256
            if b > 127: b -= 256
            result = max(-128, min(127, (a * b) >> 8))
            bus.WriteByte(self.dst_addr + i,
                          result if result >= 0 else result + 256)

    def _add_int8(self, bus):
        """
        Element-wise add: dst[i] = saturate(src[i] + src[i + n_elem])
        """
        for i in range(self.n_elem):
            a = bus.ReadByte(self.src_addr + i)
            b = bus.ReadByte(self.src_addr + self.n_elem + i)
            if a > 127: a -= 256
            if b > 127: b -= 256
            result = max(-128, min(127, a + b))
            bus.WriteByte(self.dst_addr + i,
                          result if result >= 0 else result + 256)
