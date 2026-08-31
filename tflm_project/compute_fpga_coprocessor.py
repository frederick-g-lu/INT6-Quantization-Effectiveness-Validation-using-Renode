"""
compute_fpga_coprocessor.py

FPGA as a quantized-math co-processor model (not a CPU replacement).

The FPGA performs exactly two operations, dispatched by the CPU:
  1. INT6 -> INT8 unpack        (data conversion)
  2. Quantized INT8 MAC array   (the multiply-accumulate math
                                  inside CONV_2D / DEPTHWISE_CONV_2D)

The CPU retains control flow, dispatch overhead, memory movement,
and all non-MAC ops (PAD, RESHAPE, SOFTMAX, MEAN, etc).

This model separates each conv layer's cycles into:
  - MAC cycles      : the actual multiply-accumulate work
                       (offloadable to FPGA)
  - Overhead cycles : loop control, address generation, data
                       staging (stays on CPU regardless of FPGA)
"""

LAYERS = [
    ("CONV_2D",           167539282, False),
    ("DEPTHWISE_CONV_2D",  66807177, True),
    ("CONV_2D",           104350341, False),
    ("PAD",                 5347312, True),
    ("DEPTHWISE_CONV_2D",  33583076, True),
    ("CONV_2D",            93088103, False),
    ("DEPTHWISE_CONV_2D",  66027506, True),
    ("CONV_2D",           175261845, False),
    ("PAD",                 2684246, True),
    ("DEPTHWISE_CONV_2D",  16774958, True),
    ("CONV_2D",            87560140, False),
    ("DEPTHWISE_CONV_2D",  32435858, True),
    ("CONV_2D",           169675782, False),
    ("PAD",                 1368299, True),
    ("DEPTHWISE_CONV_2D",   8390952, True),
    ("CONV_2D",            84818198, False),
    ("DEPTHWISE_CONV_2D",  15645014, True),
    ("CONV_2D",           166905561, False),
    ("DEPTHWISE_CONV_2D",  15645921, True),
    ("CONV_2D",           166919149, False),
    ("DEPTHWISE_CONV_2D",  15646410, True),
    ("CONV_2D",           166917939, False),
    ("DEPTHWISE_CONV_2D",  15654372, True),
    ("CONV_2D",           166941154, False),
    ("DEPTHWISE_CONV_2D",  15659195, True),
    ("CONV_2D",           166947040, False),
    ("PAD",                  714827, True),
    ("DEPTHWISE_CONV_2D",   4202279, True),
    ("CONV_2D",            83486893, False),
    ("DEPTHWISE_CONV_2D",   7281800, True),
    ("CONV_2D",           165585242, False),
    ("MEAN",                1087291, True),
    ("CONV_2D",            13198554, False),
    ("SHAPE",                    99, True),
    ("STRIDED_SLICE",           819, True),
    ("PACK",                    191, True),
    ("RESHAPE",               3007, True),
    ("SOFTMAX",             286727, True),
]

# ── MAC-bearing op types (contain quantized multiply-accumulate) ──
MAC_OPS = {"CONV_2D", "DEPTHWISE_CONV_2D"}

CLOCK_HZ             = 61_440_000
N_WEIGHTS            = 4_200_000
SW_CYCLES_PER_WEIGHT = 4
FPGA_UNPACK_SPEEDUP  = 8

# Fraction of a MAC-op layer's cycles that ARE the MAC math itself
# vs loop/address/staging overhead. On Cortex-M4F reference kernels
# (no CMSIS-NN, no SIMD) roughly 60-75% of cycles in a conv layer
# are the multiply-accumulate inner loop; the rest is index math,
# im2col-style data staging, and bounds checking.
MAC_FRACTION_OF_LAYER = 0.70

# FPGA quantized MAC array throughput vs Cortex-M4F reference kernel
# Conservative small fabric / aggressive full systolic array
FPGA_MAC_SPEEDUPS = {"conservative": 4, "moderate": 8, "aggressive": 16}

total_cycles = sum(c for _, c, _ in LAYERS)
mac_layer_cycles     = sum(c for name, c, _ in LAYERS if name in MAC_OPS)
non_mac_layer_cycles = total_cycles - mac_layer_cycles

mac_math_cycles      = int(mac_layer_cycles * MAC_FRACTION_OF_LAYER)
mac_overhead_cycles  = mac_layer_cycles - mac_math_cycles

sw_translation   = N_WEIGHTS * SW_CYCLES_PER_WEIGHT
fpga_translation = sw_translation // FPGA_UNPACK_SPEEDUP

print("=" * 70)
print("FPGA AS QUANTIZED-MATH CO-PROCESSOR — CORRECTED MODEL")
print("=" * 70)
print(f"""
Scope of FPGA acceleration (per your correction):
  1. INT6 -> INT8 unpack   : hardware bit-parallel extraction
  2. Quantized INT8 MACs   : hardware multiply-accumulate array
FPGA does NOT touch: PAD, RESHAPE, SHAPE, STRIDED_SLICE, PACK,
MEAN, SOFTMAX, or CPU dispatch/control overhead.
""")

print(f"  Total inference cycles         : {total_cycles:>14,}")
print(f"  Cycles in MAC-bearing layers    : {mac_layer_cycles:>14,} "
      f"({mac_layer_cycles/total_cycles*100:.1f}%)")
print(f"    of which MAC math (70%)       : {mac_math_cycles:>14,}")
print(f"    of which loop/overhead (30%)  : {mac_overhead_cycles:>14,}")
print(f"  Cycles in non-MAC ops           : {non_mac_layer_cycles:>14,} "
      f"({non_mac_layer_cycles/total_cycles*100:.1f}%)")

print(f"\n{'=' * 70}")
print(f"HYBRID CPU+FPGA MODEL")
print(f"{'=' * 70}")
print(f"""
  Cycles that REMAIN on CPU regardless of FPGA:
    - non-MAC ops (PAD/RESHAPE/etc)      : {non_mac_layer_cycles:,}
    - MAC-layer loop/staging overhead    : {mac_overhead_cycles:,}
    - Dispatch cost to FPGA (per layer)  : modeled below

  Cycles OFFLOADED to FPGA:
    - MAC math itself                    : {mac_math_cycles:,}
    - INT6->INT8 unpack (if INT6 mode)   : {sw_translation:,} (SW) 
                                            {fpga_translation:,} (FPGA)
""")

# Dispatch overhead: writing 4 control registers + polling status
# per MAC layer invocation. 38 layers total, 27 are MAC layers.
n_mac_layers = sum(1 for name, _, _ in LAYERS if name in MAC_OPS)
DISPATCH_CYCLES_PER_CALL = 40  # register writes + poll loop, conservative
dispatch_overhead = n_mac_layers * DISPATCH_CYCLES_PER_CALL

print(f"  MAC layer count                 : {n_mac_layers}")
print(f"  FPGA dispatch overhead          : {dispatch_overhead:,} cycles "
      f"(negligible)")

print(f"\n{'=' * 70}")
print(f"RESULTS TABLE")
print(f"{'=' * 70}\n")

def hybrid_cycles(fpga_speedup, use_fpga_unpack):
    translation = fpga_translation if use_fpga_unpack else sw_translation
    fpga_mac    = mac_math_cycles // fpga_speedup
    return (non_mac_layer_cycles +
            mac_overhead_cycles +
            fpga_mac +
            translation +
            dispatch_overhead)

scenarios = [
    ("INT8 CPU only (baseline)",
     total_cycles),
    ("INT6 CPU only + SW unpack",
     total_cycles + sw_translation),  # naive: no memory benefit modeled here on purpose
    ("INT8 CPU + FPGA MAC (4x)",
     hybrid_cycles(4, use_fpga_unpack=False) - sw_translation),  # no INT6, no unpack needed
    ("INT8 CPU + FPGA MAC (8x)",
     hybrid_cycles(8, use_fpga_unpack=False) - sw_translation),
    ("INT8 CPU + FPGA MAC (16x)",
     hybrid_cycles(16, use_fpga_unpack=False) - sw_translation),
    ("INT6 CPU + SW unpack + FPGA MAC (8x)",
     hybrid_cycles(8, use_fpga_unpack=False)),
    ("INT6 CPU + FPGA unpack + FPGA MAC (8x)",
     hybrid_cycles(8, use_fpga_unpack=True)),
    ("INT6 CPU + FPGA unpack + FPGA MAC (16x)",
     hybrid_cycles(16, use_fpga_unpack=True)),
]

print(f"  {'Scenario':<42} {'Cycles':>14} {'Time(ms)':>10} {'Speedup':>9}")
print(f"  {'-'*80}")
for name, cyc in scenarios:
    ms = cyc / CLOCK_HZ * 1000
    sp = total_cycles / cyc
    print(f"  {name:<42} {cyc:>14,} {ms:>10.1f} {sp:>8.2f}x")

print(f"\n{'=' * 70}")
print(f"KEY CONCLUSIONS — FPGA AS QUANTIZED-MATH ASSIST")
print(f"{'=' * 70}")
best_cyc = hybrid_cycles(16, use_fpga_unpack=True)
print(f"""
1. FPGA accelerates ONLY the MAC math inside quantized conv layers
   ({mac_math_cycles:,} of {total_cycles:,} cycles, {mac_math_cycles/total_cycles*100:.1f}% of total)
   Everything else (data staging, control flow, non-conv ops)
   still runs on the CPU and caps the achievable speedup.

2. Software INT6 alone is not competitive:
   {total_cycles:,} -> {total_cycles+sw_translation:,} cycles
   (translation overhead with no compensating benefit modeled)

3. FPGA MAC assist alone (INT8, no quantization change) already
   gives a real speedup by removing only the arithmetic bottleneck:
   8x MAC speedup -> {total_cycles/(hybrid_cycles(8, use_fpga_unpack=False)-sw_translation):.2f}x overall
   This isolates the FPGA's value independent of INT6.

4. Combining INT6 + FPGA unpack + FPGA MAC gives the best result:
   {total_cycles:,} -> {best_cyc:,} cycles = {total_cycles/best_cyc:.2f}x speedup
   Because the CPU-bound floor (non-MAC ops + staging overhead =
   {non_mac_layer_cycles+mac_overhead_cycles:,} cycles) sets a hard ceiling on speedup
   regardless of FPGA MAC array size — this is Amdahl's Law again,
   now applied correctly to what the FPGA actually touches.

FPGA MOTIVATION STATEMENT (corrected):
  The FPGA is a quantized-math co-processor, not a full accelerator.
  It removes two specific costs: (a) INT6->INT8 unpacking, and
  (b) the multiply-accumulate inner loop of INT8 quantized conv
  layers. It leaves data staging, control flow, and non-MAC ops on
  the CPU. Because MAC math is only {mac_math_cycles/total_cycles*100:.0f}% of total cycles, the
  maximum theoretical speedup is bounded even with an infinitely
  fast FPGA MAC array — demonstrating why FPGA sizing should target
  the {mac_math_cycles/total_cycles*100:.0f}% MAC fraction specifically, not the whole model.
""")
