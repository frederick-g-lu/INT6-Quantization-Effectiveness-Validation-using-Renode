# Kernel Contract

## Timed core

For a vector length `K`, every arm implements the same integer operation:

`acc = sum(w[i] * x[i])` for `i` from `0` through `K - 1`.

The weight `w[i]` is a raw six-bit two's-complement pattern from the canonical
24-bit image and is sign-extended to the signed INT6 range before the multiply.
The activation `x[i]` is a signed INT8 value. The accumulator is a signed
32-bit integer. These operand widths and the accumulator width are **Sourced**
from `COPILOT-PLAN.md` and the existing INT6 RTL.

## Outside the timed core

The following handling is an **Assumption** for the Phase 2 golden contract:

- Activation and weight zero-point or affine-offset corrections are not applied
  inside the raw dot product.
- Bias addition, requantization, and ReLU6 are outside the timed core.
- If those operations are used by a complete model, they must be applied
  identically and outside the timed core for every arm.

The golden vectors therefore compare only the raw signed dot product. They do
not claim end-to-end TFLM or AIMET output equivalence.

## Packing boundary

The input weight stream uses the canonical layout in
[INT6_FORMAT.md](INT6_FORMAT.md). A vector may end at any `K`; the generator
decodes only the requested number of codes and does not treat padded codes as
operands.