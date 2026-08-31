"""
int6_int8_packing.py  (CORRECTED)

Vector x Scalar packing: pack two independent weight values (w0, w1)
into one wide multiplier operand, multiply against a single shared
activation value (act), extract both products from ONE hardware
multiply.

CORRECTION FROM PREVIOUS VERSION:
The shift amount k was previously computed as (weight_bits + act_bits
- 1), which is one bit too narrow. The worst-case product magnitude
occurs at w0=w_min, act=a_min (INT_MIN x INT_MIN), giving a value of
exactly 2^(weight_bits+act_bits-2) -- which is ONE MORE than the max
value representable in a (weight_bits+act_bits-1)-bit signed field
(2^(weight_bits+act_bits-2) - 1). This is the standard asymmetric
two's-complement boundary bug (|min| = max + 1) and was caught by
exhaustive validation, exactly as intended.

Fix: k = weight_bits + act_bits (one additional bit of headroom).
"""

def required_pack_width(weight_bits: int, act_bits: int):
    """
    k = shift amount between the two packed weight slots.
    total = full signed width needed for the packed operand A.

    Derivation (corrected):
      Worst-case |w0 * act| = 2^(weight_bits-1) * 2^(act_bits-1)
                             = 2^(weight_bits+act_bits-2)
      Need this representable as a signed k-bit value:
        2^(k-1) - 1 >= 2^(weight_bits+act_bits-2)
        =>  k >= weight_bits + act_bits
      k = weight_bits + act_bits   (minimal safe value)

      A = (w1 << k) + w0
      total width for A = k + weight_bits  (w1's own signed width,
                                             shifted up by k)
    """
    k = weight_bits + act_bits
    total = k + weight_bits
    return total, k


def pack(w0: int, w1: int, k: int) -> int:
    return (w1 << k) + w0


def unpack_and_multiply(w0: int, w1: int, act: int, k: int):
    A = pack(w0, w1, k)
    product = A * act

    mask = (1 << k) - 1
    low_bits = product & mask
    if low_bits & (1 << (k - 1)):
        w0_act = low_bits - (1 << k)
    else:
        w0_act = low_bits

    remainder = product - w0_act
    w1_act = remainder // (1 << k)

    return w0_act, w1_act


def exhaustive_validate(weight_bits: int, act_bits: int) -> dict:
    total_width, k = required_pack_width(weight_bits, act_bits)

    w_min, w_max = -(2 ** (weight_bits - 1)), 2 ** (weight_bits - 1) - 1
    a_min, a_max = -(2 ** (act_bits - 1)), 2 ** (act_bits - 1) - 1

    mismatches = 0
    tested = 0
    max_abs_operand = 0
    first_failure = None

    for w0 in range(w_min, w_max + 1):
        for w1 in range(w_min, w_max + 1):
            for act in range(a_min, a_max + 1):
                tested += 1
                w0_act_ref = w0 * act
                w1_act_ref = w1 * act

                w0_act_got, w1_act_got = unpack_and_multiply(w0, w1, act, k)

                if (w0_act_got, w1_act_got) != (w0_act_ref, w1_act_ref):
                    mismatches += 1
                    if first_failure is None:
                        first_failure = (w0, w1, act,
                                          (w0_act_ref, w1_act_ref),
                                          (w0_act_got, w1_act_got))

                A = pack(w0, w1, k)
                max_abs_operand = max(max_abs_operand, abs(A))

    operand_bits_used = max_abs_operand.bit_length() + 1

    return {
        "weight_bits": weight_bits,
        "act_bits": act_bits,
        "shift_k": k,
        "required_operand_bits": total_width,
        "measured_operand_bits_used": operand_bits_used,
        "tested_combinations": tested,
        "mismatches": mismatches,
        "first_failure": first_failure,
        "PASS": mismatches == 0,
    }


if __name__ == "__main__":
    print("=" * 78)
    print("VECTOR x SCALAR PACKING -- EXHAUSTIVE VALIDATION (CORRECTED)")
    print("2 weights x 1 shared activation, single hardware multiply")
    print("=" * 78)

    HW_LANE_16 = 16
    HW_LANE_32 = 32

    configs = [
        ("INT6 weight x INT8 activation  (your actual scheme)", 6, 8),
        ("INT8 weight x INT8 activation  (comparison baseline)", 8, 8),
        ("INT6 weight x INT6 activation  (theoretical)",         6, 6),
    ]

    all_passed = True
    for label, wb, ab in configs:
        result = exhaustive_validate(wb, ab)
        fits_16 = result["required_operand_bits"] <= HW_LANE_16
        fits_32 = result["required_operand_bits"] <= HW_LANE_32
        margin_32 = HW_LANE_32 - result["required_operand_bits"]

        print(f"\n{label}")
        print(f"  Shift amount k          : {result['shift_k']} bits")
        print(f"  Required operand width  : {result['required_operand_bits']} bits")
        print(f"  Fits 16x16 hard lane    : {'YES' if fits_16 else 'NO'}")
        print(f"  Fits 32x32 hard lane    : {'YES' if fits_32 else 'NO'}"
              f"{f'  (margin: {margin_32} bits)' if fits_32 else ''}")
        print(f"  Combinations tested     : {result['tested_combinations']:,}")
        print(f"  Mismatches              : {result['mismatches']}")
        print(f"  VALIDATION              : "
              f"{'PASS' if result['PASS'] else 'FAIL'}")
        if not result["PASS"]:
            all_passed = False
            print(f"  First failure           : {result['first_failure']}")

    print("\n" + "=" * 78)
    print("RESULT" if all_passed else "STILL FAILING -- DO NOT PROCEED TO RTL")
    print("=" * 78)
