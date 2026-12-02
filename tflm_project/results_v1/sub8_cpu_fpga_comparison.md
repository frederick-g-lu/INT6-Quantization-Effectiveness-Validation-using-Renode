# CPU versus FPGA+CPU sub-8 comparison

**Test date:** 2026-09-28  
**Conclusion status:** No full-inference speed conclusion is supported by the available environment.

## Requested comparison

The requested experiment has four cases using the same model inputs and output checks:

| Model | CPU-only | FPGA+CPU |
|---|---|---|
| INT8 weights / INT8 activations | full inference timing | full inference timing with custom fabric path |
| INT6 weights / INT8 activations | full inference timing including unpacking | full inference timing including setup and transfer |

The custom fabric must be connected to the software path. A conversion-only peripheral is insufficient unless its transfer, setup, and result costs are included.

## Environment checks

The following relevant tools were available:

- Renode 1.17.0 (`1.17.0+20260907gitf1dd1b4af`)
- Icarus Verilog 13.0 (`v13_0-dirty`)
- Verilator 5.052
- Python 3 with NumPy 2.5.3

The following required full-model execution dependencies were unavailable:

- `arm-none-eabi-g++`
- PyTorch
- ONNX / ONNX Runtime
- TensorFlow / TFLite Runtime
- EOS S3 firmware ELF files
- A connected board or serial device
- EOS S3 FPGA synthesis/place-and-route tools

Therefore a Cortex-M4 firmware inference and a complete Renode firmware inference could not be run in this environment.

## Tests performed

### INT6 reference and RTL primitive

Command, run from `tflm_project`:

```sh
python3 benchmarks/run_int6_dot_product.py --groups 7
python3 benchmarks/run_int6_dot_product.py --groups 8
```

Both runs used the first 27 weights of the MobileNetV1 `conv_stem` filter from
`weights.hex` and deterministic signed INT8 activations, with a zero-padded
final lane.

Observed result for both runs:

```text
software oracle: -1243
RTL result:      -1243
RTL cycles:      7 or 8 accepted groups
classification:  RTL-simulated correctness
```

This is a dot-product primitive test, not full model inference and not MCU timing.

### Renode FPGA+CPU register-path proxy

Command, run from the repository root:

```sh
tflm_project/benchmarks/run_int6_dot_product_renode.sh
```

Observed:

```text
STATUS = 0x00000002 (done)
RESULT = 0xFFFFFB25 (-1243)
CYCLES = 0x00000007
RENODE_SIM_PASS result=-1243 groups=7 modeled_cycles=7
```

Classification: **Renode-functional**. The functional Python peripheral reads
modeled SRAM, decodes four signed INT6 values, multiplies four signed INT8
activations, and accumulates the result. It does not execute the SystemVerilog
RTL, model a calibrated EOS S3 FPGA clock, or measure CPU instruction time.

## Full-inference test matrix

| Case | Result | Reason |
|---|---|---|
| INT8 CPU-only MobileNetV1 | Not run | No Cortex-M4 firmware ELF/toolchain; host ML runtimes unavailable |
| INT8 FPGA+CPU MobileNetV1 | Not run | No firmware path invokes a full-model FPGA operation; no connected hardware or calibrated Renode timing model |
| INT6 CPU-only MobileNetV1 | Not run | No Cortex-M4 firmware ELF/toolchain; host ML runtimes unavailable |
| INT6 FPGA+CPU MobileNetV1 | Not run | Only a validated dot-product Renode primitive exists; no full-model accelerator integration |

## Why no speedup conclusion is reported

The current Renode peripheral reports one modeled cycle per four-lane group.
That value is not a measured CPU or FPGA execution interval. A valid comparison
must measure the same workload and include all costs:

```text
CPU-only = CPU setup + INT8 MAC
         or CPU setup + INT6 unpack + MAC

FPGA+CPU = CPU setup + weight transfer + activation transfer
         + FPGA operation + result transfer + polling/interrupt overhead
```

The current 27-term primitive is too small to infer a layer-level result. Its
packed weights occupy 21 bytes and its activations occupy 28 bytes, before
control and result traffic. Depthwise layers have K=9 terms and are more
overhead-dominated. Pointwise and FC inner products (K up to 1024) can
amortize movement. Break-even must be reported per layer kind. Renode
Cortex-M4 figures are modeled; board DWT against a CMSIS-NN-style kernel
is the defensible CPU baseline.

## Current conclusion

The performed tests establish that the canonical INT6 representation can be
consumed correctly by the software oracle, RTL primitive, and Renode functional
register path. They do **not** establish that FPGA+CPU processing is faster than
CPU-only processing, and they do not establish that it is equally fast.

The scientifically supported conclusion is:

> FPGA+CPU acceleration for sub-8 weights remains plausible but unmeasured. No
> inference-speed benefit or lack of benefit can be concluded from the current
> tests.

A future complete experiment must build matched INT8 and INT6 firmware, add
CPU-only reference kernels, connect the dot-product operation to the model's
layer execution, measure several layer-shaped lengths, include all transfer and
control costs, and report repeated CPU-cycle distributions alongside Renode
model outputs. Any Renode timing must remain labeled modeled or analytical until
calibrated against an EOS S3 implementation.

## Reproducible four-case harness

The executable harness is:

```sh
python3 benchmarks/run_four_case_comparison.py
```

It maps the four cases to these Renode scripts and firmware artifacts:

| Case | Rescue script | Required ELF |
|---|---|---|
| INT8 CPU-only | `mobilenet.resc` | `mobilenet_v1_int8_eos_s3_renode.elf` |
| INT8 FPGA+CPU | `mobilenet_fpga_int8.resc` | `mobilenet_v1_int8_eos_s3_renode.elf` |
| INT6 CPU-only | `mobilenet_int6.resc` | `mobilenet_v1_int6sim_eos_s3_renode.elf` |
| INT6 FPGA+CPU | `mobilenet_fpga_int6.resc` | `mobilenet_v1_int6sim_eos_s3_renode.elf` |

Each firmware run must emit the same model, input, and output hashes plus
`SETUP_CYCLES`, `TRANSFER_CYCLES`, `CONVERSION_CYCLES`, `COMPUTE_CYCLES`,
`POLL_CYCLES`, `RESULT_CYCLES`, `TOTAL_CYCLES`, and `DONE`. The runner checks
that phase cycles sum to the total and refuses to compare cases with differing
model or input hashes.

FPGA cases must additionally emit `FPGA_DISPATCHES` greater than zero. CPU-only
cases must emit `FPGA_DISPATCHES=0`; this prevents accidentally comparing two
CPU binaries under different Renode script names.

Current execution result:

```text
FULL_COMPARISON_NOT_RUN
missing firmware ELF for all four cases
```

This is an intentional prerequisite failure. The case scripts alone do not
make the current TFLM firmware invoke the custom FPGA operation; the FPGA
cases remain invalid until firmware instrumentation and fabric dispatch are
implemented and the required markers appear in the UART logs.

The existing build was also attempted with `make all` from `tflm_project`. It
stopped before compilation with:

```text
make: arm-none-eabi-g++: No such file or directory
```

No ELF was generated. The current `main_renode_v1.cpp` and
`main_renode_v1_int6sim.cpp` call `interpreter.Invoke()` but do not include or
call `fpga_driver.h`; creating renamed copies of those ELFs would therefore
not constitute FPGA integration and is intentionally prohibited by the
`FPGA_DISPATCHES` check.

## Baseline firmware build and boot update

A user-space Arm GNU toolchain 14.2.Rel1 was downloaded and extracted outside
the repository under `/tmp`. With that toolchain, the existing Makefile
successfully produced the two CPU firmware artifacts:

```text
mobilenet_v1_int8_eos_s3_renode.elf
mobilenet_v1_int6sim_eos_s3_renode.elf
```

These are CPU-only artifacts; no FPGA variants were produced.

The INT8 ELF booted in Renode and reached TFLM tensor allocation, then failed
with the UART message:

```text
Failed to resize buffer. Requested: 1663488, available 420036, missing: 1243452
```

The INT6sim ELF booted and entered TFLM inference. During a 60-second Renode
run it emitted layer timing output, including `CONV_2D` and
`DEPTHWISE_CONV_2D` events, but did not reach a completed inference marker
before the timeout. These are Renode CPU-model observations, not hardware
measurements.
