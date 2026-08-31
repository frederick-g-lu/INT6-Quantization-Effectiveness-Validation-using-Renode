"""
compute_amdahl_speedup.py

Correct Amdahl analysis using actual profiling data.
Demonstrates why FPGA acceleration is necessary and where
it provides the greatest return.
"""

# ── Layer data from Renode INT8 profiling ─────────────────────────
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

CLOCK_HZ             = 61_440_000
N_WEIGHTS            = 4_200_000
SW_CYCLES_PER_WEIGHT = 4
FPGA_UNPACK_SPEEDUP  = 8

# FPGA MAC array speedup for compute-bound CONV_2D layers
# Conservative: 4x  (small fabric, limited parallelism)
# Moderate:     8x  (medium systolic array)
# Aggressive:  16x  (full systolic array, pipeline saturated)
FPGA_COMPUTE_SPEEDUPS = {
    "conservative": 4,
    "moderate":     8,
    "aggressive":  16,
}

total_cycles   = sum(c for _, c, _ in LAYERS)
memory_cycles  = sum(c for _, c, m in LAYERS if m)
compute_cycles = sum(c for _, c, m in LAYERS if not m)
sw_translation = N_WEIGHTS * SW_CYCLES_PER_WEIGHT
fpga_translation = sw_translation // FPGA_UNPACK_SPEEDUP

f_memory  = memory_cycles  / total_cycles
f_compute = compute_cycles / total_cycles

print("=" * 70)
print("AMDAHL ANALYSIS — INT6 vs INT8 on EOS S3 MobileNetV1")
print("=" * 70)
print(f"\nINT8 baseline")
print(f"  Total cycles    : {total_cycles:>16,}")
print(f"  Compute-bound   : {compute_cycles:>16,}  ({f_compute*100:.1f}%)")
print(f"  Memory-bound    : {memory_cycles:>16,}  ({f_memory*100:.1f}%)")
print(f"  Inference time  : {total_cycles/CLOCK_HZ*1000:>16.1f} ms")

print(f"\n{'=' * 70}")
print(f"WHY INT6 ALONE GIVES MINIMAL BENEFIT")
print(f"{'=' * 70}")

# INT6 memory benefit only
int6_mem_only_cycles = int(
    compute_cycles / 1.00 +
    memory_cycles  / 1.33
)
int6_sw_total = int6_mem_only_cycles + sw_translation
int6_fpga_translation_total = int6_mem_only_cycles + fpga_translation

print(f"\n  INT6 only reduces memory traffic (14.1% of cycles)")
print(f"  Compute-bound 85.9% is UNCHANGED by quantization")
print()
print(f"  INT6 cycles (memory benefit only)    : {int6_mem_only_cycles:>14,}")
print(f"  INT6 speedup (memory benefit only)   : "
      f"{total_cycles/int6_mem_only_cycles:>13.3f}x")
print(f"  INT6 + SW translation penalty        : {int6_sw_total:>14,}")
print(f"  INT6 + SW speedup (realistic)        : "
      f"{total_cycles/int6_sw_total:>13.3f}x  ← may be NEGATIVE")
print(f"  INT6 + FPGA translation              : "
      f"{int6_fpga_translation_total:>14,}")
print(f"  INT6 + FPGA translation speedup      : "
      f"{total_cycles/int6_fpga_translation_total:>13.3f}x")

print(f"\n{'=' * 70}")
print(f"WHERE FPGA ACTUALLY HELPS — COMPUTE-BOUND CONV_2D (85.9%)")
print(f"{'=' * 70}")
print(f"\n  Accelerating compute-bound layers via FPGA MAC array:")
print(f"  {'Scenario':<20} {'FPGA cyc/layer':>15} {'Total cycles':>14} "
      f"{'Speedup':>10} {'Time (ms)':>10}")
print(f"  {'-'*72}")

for label, fpga_speedup in FPGA_COMPUTE_SPEEDUPS.items():
    # FPGA handles compute-bound layers
    # CPU still handles memory-bound layers
    fpga_compute = compute_cycles // fpga_speedup
    hybrid_cycles = fpga_compute + memory_cycles + fpga_translation
    speedup = total_cycles / hybrid_cycles
    time_ms = hybrid_cycles / CLOCK_HZ * 1000
    print(f"  {label:<20} {fpga_speedup:>15}x {hybrid_cycles:>14,} "
          f"{speedup:>9.3f}x {time_ms:>9.1f} ms")

print(f"\n{'=' * 70}")
print(f"COMPLETE COMPARISON TABLE")
print(f"{'=' * 70}")

scenarios = [
    ("INT8 software only",
     total_cycles, "baseline"),
    ("Naive 1.33x sim (wrong)",
     int(total_cycles / 1.33), "incorrect — uniform scaling"),
    ("INT6 Amdahl (no overhead)",
     int6_mem_only_cycles, "memory benefit only"),
    ("INT6 + SW translation",
     int6_sw_total, "realistic worst case"),
    ("INT6 + FPGA translation",
     int6_fpga_translation_total, "translation accelerated"),
    ("INT6 + FPGA 4x compute",
     compute_cycles//4 + memory_cycles + fpga_translation, "conservative FPGA"),
    ("INT6 + FPGA 8x compute",
     compute_cycles//8 + memory_cycles + fpga_translation, "moderate FPGA"),
    ("INT6 + FPGA 16x compute",
     compute_cycles//16 + memory_cycles + fpga_translation, "aggressive FPGA"),
]

print(f"\n  {'Scenario':<32} {'Cycles':>14} {'Time(ms)':>10} "
      f"{'Speedup':>9} {'Notes'}")
print(f"  {'-'*85}")
baseline = total_cycles
for name, cyc, note in scenarios:
    ms      = cyc / CLOCK_HZ * 1000
    speedup = baseline / cyc
    marker  = " ←" if "FPGA 8x" in name else ""
    print(f"  {name:<32} {cyc:>14,} {ms:>10.1f} "
          f"{speedup:>8.3f}x  {note}{marker}")

print(f"\n{'=' * 70}")
print(f"KEY CONCLUSIONS FOR FPGA MOTIVATION")
print(f"{'=' * 70}")
print(f"""
1. INT6 quantization ALONE: {total_cycles/int6_mem_only_cycles:.3f}x speedup
   → Nearly useless because 85.9% of compute is ALU-bound not memory-bound
   → INT6 only saves memory bandwidth which is a minor bottleneck here

2. INT6 + software translation: {total_cycles/int6_sw_total:.3f}x speedup
   → Potentially SLOWER than INT8 due to unpack overhead
   → This is the "naive" INT6 implementation without hardware support

3. INT6 + FPGA translation: {total_cycles/int6_fpga_translation_total:.3f}x speedup
   → Translation overhead reduced 8x by parallel bit extraction
   → Small net gain but demonstrates hardware necessity

4. INT6 + FPGA MAC array (8x): {total_cycles/(compute_cycles//8+memory_cycles+fpga_translation):.3f}x speedup
   → FPGA accelerates the 85.9% compute-bound layers
   → THIS is the primary FPGA motivation
   → Reduces pointwise CONV_2D from {compute_cycles:,} to {compute_cycles//8:,} cycles

FPGA MOTIVATION STATEMENT:
  Software INT6 is insufficient because the compute bottleneck
  (85.9% of inference time) is insensitive to quantization level.
  An FPGA MAC array operating on INT6 arithmetic achieves the
  combined benefit of:
    a) Reduced weight storage (75% of INT8 = {N_WEIGHTS*6//8/1024:.0f} KB vs {N_WEIGHTS//1024:.0f} KB)
    b) Reduced memory bandwidth (INT6 loads = 75% of INT8)
    c) Parallel MAC execution (8-16x throughput on compute layers)
  Without (c), benefits (a) and (b) are insufficient to overcome
  the software translation overhead and the compute bottleneck.
""")
