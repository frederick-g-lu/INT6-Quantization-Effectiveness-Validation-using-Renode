# INT6 dot-product RTL experiment: reproducible first hardware slice

**Run date:** 2026-09-28  
**Status:** RTL implemented and simulated; no EOS S3 board run, FPGA synthesis, or hardware speed claim.  
**Question:** Can the project's canonical four-INT6-per-24-bit weight words be consumed by a four-lane INT6-by-INT8 accumulator with bit-exact output?

## Abstract

This experiment implements a streaming four-lane signed INT6-by-INT8 dot-product engine and exercises it with a MobileNetV1 `conv_stem` filter extracted from the repository's canonical `weights.hex`. An independent Python arithmetic oracle and Icarus Verilog simulation both produce an accumulator result of -1243 for the specified deterministic activation vector. With back-to-back input groups, the RTL's busy-cycle counter reports seven cycles for seven groups. This is RTL-simulated correctness and a cycle count for this RTL protocol only. It is not a measurement of EOS S3 FPGA frequency, latency, throughput, area, energy, or end-to-end acceleration. The activation vector is synthetic, not a captured MobileNet activation tensor. The RTL has a streaming signal interface and is not yet connected to an EOS S3 bus, memory, DMA engine, or firmware driver.

## Relation to the research question

The project asks whether INT6 representation plus hardware can provide a useful system-level advantage for quantized models. This slice checks a necessary condition: the packed codes can enter a multi-lane arithmetic datapath and give the same integer result as software. It does not yet test the central performance hypothesis. In particular, a seven-cycle RTL count cannot be compared with MCU time until the board interface, data movement, clocks, and equivalent MCU baseline are measured under a common protocol.

## Materials and provenance

| Item | Specification |
|---|---|
| Model artifact | MobileNetV1 AIMET INT6 weights, per-channel, `post_training_tf_enhanced`, as identified in `results_v1/mobilenet_v1_int6_weight_manifest.json` |
| Tensor | `conv_stem`, shape `[32, 3, 3, 3]`, flattened in the recorded PyTorch/C traversal order |
| Arithmetic slice | First output filter: first 27 codes in the flattened tensor |
| Canonical weight image | `tflm_project/models_v1_int6/weights.hex`; first four codes occupy bits `[5:0]`, `[11:6]`, `[17:12]`, and `[23:18]` in each 24-bit word |
| Weight image SHA-256 at run | `f9a27e611a636ced09008c8b1f8dde5c04690067da05ca09ba4d1be4c6156ab3` |
| Manifest SHA-256 at run | `5841fe4f2b05710241db514c521d7aeae1a9b0788a078584ef98b505e349c2ad` |
| Activations | Synthetic deterministic INT8 sequence `((i * 37 + 11) mod 256) - 128`, for `i=0..26`; lane 3 of the final group is zero padded |
| Reference | Python signed-code decode and exact-integer multiply-accumulate in `benchmarks/run_int6_dot_product.py` |
| RTL | `rtl/design_int6_dot_product.sv`; one accepted group performs four signed products and adds them to a 32-bit accumulator |

The 27-weight filter length is not divisible by four. The final canonical 24-bit word therefore also contains the first code of the next output filter. The experiment preserves that original packed word and supplies zero in the corresponding activation lane so the adjacent filter code contributes zero. It does not rewrite or claim a filter-aligned model image. Any later firmware packing or DMA layout must preserve this boundary behavior or explicitly define a new image format and account for its conversion cost.

This result is a **raw signed dot product**. It does not apply AIMET affine
offsets, activation zero-points, bias, requantization, or ReLU6, and it
does not prove batch-norm was folded before quantization. Most weight
channels are asymmetric (`offset != -32`); matching AIMET integer codes
is not the same as matching a quantized layer output. Full-model INT6
storage is about 3.01 MiB and is not shown to fit EOS S3 SRAM or
QuickFeather flash.


## RTL protocol under test

The module accepts `start` with a positive `group_count`, then accepts `in_valid` groups while `in_ready` is asserted. A weight group is 24 bits; activation lane `i` is byte `8*i +: 8`. Each accepted group contributes four signed products. `done` pulses when the requested number of groups has been accepted; `result` holds the final 32-bit sum. `cycle_count` increments on every busy cycle, including input stalls. The tested driver supplies one group every cycle, so seven groups produce seven counted busy cycles. The module does not itself provide MMIO, operand memory, bus arbitration, backpressure from a memory system, or output quantization.

## Procedure

Run from `tflm_project`:

```sh
python3 benchmarks/run_int6_dot_product.py --groups 7
python3 benchmarks/run_int6_dot_product.py --groups 8
verilator --lint-only --sv rtl/design_int6_dot_product.sv rtl/tb_int6_dot_product.sv
iverilog -g2012 -s tb_model_weights -o /tmp/model_weights_tb rtl/design_a_unpack.sv rtl/design_a_fused_mac_lane.sv rtl/design_a_top.sv rtl/tb_model_weights.sv && vvp /tmp/model_weights_tb
python3 tests/test_packing.py
python3 tests/test_address_map.py
```

The Python runner reads the first canonical packed words, extracts signed six-bit lane values for its independent software sum, writes temporary stimulus files, compiles the RTL testbench using Icarus Verilog, and compares the RTL result and cycle counter with the oracle and requested group count. Temporary stimulus is deleted after each run. The second run adds a zero-weight group to exercise a longer transaction; it is not a second model layer.

Tool versions recorded in this environment: Icarus Verilog 13.0 (`v13_0-dirty`) and Verilator 5.052 (`2026-09-05`, revision `v5.052`). The dirty suffix is reported as printed by the installed binary.

The environment check found no `ql_symbiflow`, `yosys`, or `arm-none-eabi-g++` executable on `PATH`, and no `/dev/ttyACM*` or `/dev/ttyUSB*` device. Consequently this run could not synthesize/place-and-route the design, build EOS S3 firmware, or communicate with a connected board. The absence of those local interfaces is the reason the paper records no board measurements; it is not evidence that the target board or vendor toolchain is unavailable elsewhere.

## Results

| Run | Groups | True filter terms | Padded/ignored lanes | Software oracle | RTL result | RTL busy cycles | Classification |
|---|---:|---:|---:|---:|---:|---:|---|
| Filter-sized transaction | 7 | 27 | 1 zero-activation lane | -1243 | -1243 | 7 | RTL-simulated |
| Longer transaction | 8 | 27 | 5 zero-activation lanes | -1243 | -1243 | 8 | RTL-simulated |

The packing test also passed its exhaustive 64-code signed mapping and explicit lane-order checks. The address-map test passed for its existing C driver/Renode configuration. Verilator lint completed without diagnostics for this RTL and testbench. These checks establish simulation consistency; the address-map check does not establish an EOS S3 hardware connection.

The repository's separate model-weight RTL smoke test also passed: it decoded the first canonical codes `[21, 31, 25, 26]` and produced `-13184` for a shared activation of `-128`. This corroborates the image lane order and sign handling with the existing combinational MAC, but does not substitute for the streaming-engine result or a board run.

## Interpretation and limitations

1. The bit-level datapath works for this model-derived weight slice and test vector. No model activation was available in this experiment, so arithmetic is not yet checked against a real layer invocation.
2. The cycle counter is an RTL register exercised by the testbench. It counts accepted groups when input is continuous and counts stalls when input is not continuous. It is not a measured or synthesized maximum-frequency result.
3. There is no CPU-versus-FPGA speedup result, because there is no board execution, actual bus bridge, or measured operand-transfer path in this slice.
4. There is no synthesis area, block RAM, timing-closure, power, or full-model memory result. The RTL is only the arithmetic engine and does not include local operand storage.
5. The memory benefit of canonical INT6 remains a representation-level fact; this experiment did not load the full model on the board. The full-model deployment/storage question remains open.
6. The software oracle and RTL are independent implementations, but both consume stimulus generated from the same canonical image. Existing packing tests provide a separate exhaustive check of the lane encoding. A future validation should add actual captured INT8 activations, golden layer outputs, and randomized/boundary arithmetic tests.

## Next experimental gate

Before claiming hardware acceleration, integrate the RTL with an EOS S3-compatible fabric interface and firmware using the supported QuickLogic/F4PGA or QORC flow. First demonstrate register access and known-vector execution on a board. Then benchmark identical model-derived dot products on the Cortex-M4 and FPGA, timing both compute-only and complete calls including transfer/setup. Record board and clock configuration, input/output hashes, repeated timing distributions, synthesis/place-and-route resource and timing reports, and the exact weight/activation storage path. Full MobileNet inference is a later gate, after layer-level correctness and break-even measurements.

## Boardless Renode register-path check

Because no EOS S3 board is available, the same model-derived vector is also
sent through the Renode system bus and functional FPGA peripheral model. Run
from the repository root:

```sh
tflm_project/benchmarks/run_int6_dot_product_renode.sh
```

The launcher creates a temporary REPL with an absolute path to the checked-out
Python request script because this Renode installation resolves
`PythonPeripheral.filename` from its script context rather than the REPL's
directory. It then executes
`mobilenet_inference/int6_dot_product_renode.resc`, which writes seven packed
24-bit weight groups and 28 activation bytes into modeled SRAM, configures
`acc_in = 0`, and starts operation 3 at the `0x40020000` fabric aperture.

Observed with Renode 1.17.0:

| Register read | Value | Meaning | Classification |
|---|---:|---|---|
| STATUS | `0x00000002` | done | Renode-functional |
| RESULT | `0xFFFFFB25` (`-1243`) | matches software oracle | Renode-functional |
| CYCLES | `0x00000007` | one modeled cycle per group | Renode-functional |

This validates the software-visible register protocol and packed-data
arithmetic in the Renode model. It does not execute the SystemVerilog RTL,
measure Cortex-M or FPGA time, model transfer contention, prove EOS S3 fabric
mapping, or provide synthesis/resource/hardware evidence. The launcher checks
all three values and prints `RENODE_SIM_PASS` only when they match.
