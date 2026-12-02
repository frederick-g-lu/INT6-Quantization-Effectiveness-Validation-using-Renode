# Canonical INT6 Storage Format

This is the single authoritative storage description for the model image. The
layout is **Sourced** from `COPILOT-PLAN.md`, `tflm_project/tools/encoding/int6_packing.py`,
and `tflm_project/rtl/design_int6_dot_product.sv`.

Each group is one **Sourced** 24-bit little-endian word containing four unsigned raw
six-bit two's-complement patterns:

`w0[5:0]`, `w1[11:6]`, `w2[17:12]`, `w3[23:18]`

Byte zero is the least-significant byte. A hexadecimal line prints the word as
`byte2 byte1 byte0`. Consumers sign-extend each six-bit pattern to the signed
range `-32` through `31`.

The AIMET affine offset is separate metadata. It is not replaced by sign
extension; per-channel offsets are recorded in the weight manifest referenced
by `config/project.yaml`.