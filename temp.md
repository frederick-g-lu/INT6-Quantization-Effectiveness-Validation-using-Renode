# INT6 Quantization and Renode Validation

This repository studies packed INT6 weights and a four-lane dot-product
accelerator around an EOS S3 / Cortex-M4 workflow. Its main model workload is
MobileNetV1, a CNN. The current quantization target is **W6A8**: 6-bit weights
and 8-bit activations. INT6 is an experimental point in the storage/accuracy
trade-off, not a format required by the Cortex-M4.

This project was performed in an Arch Linux environment with a NVIDIA 3050.

## Why study INT6?

**There is no evidence here that 6-bit is required, optimal, or faster.** The
research question is whether W6A8 can save enough weight storage and transfer
traffic to justify its custom unpacking and accelerator work on this target.
The Cortex-M4 handles byte and halfword lanes natively, so W8 is the simpler
CPU format. A purpose-built int8 NPU may also make W8 the better system choice.

The widths represent different hypotheses:

| Format | Potential benefit | Main cost or unresolved question |
| --- | --- | --- |
| W8A8 | Native byte storage and the broadest existing kernel/NPU support | Largest weight payload; can exceed a device's available storage or increase weight-read traffic |
| W6A8 | 25% fewer weight bits than W8 while keeping activations byte-aligned | Custom three-byte packing and INT6 decoding may consume the savings; no system-level win is established |
| W4A8 | 50% fewer weight bits than W8; two weights align to each byte | More aggressive weight quantization and still no native 4-bit MAC; this repository has no W4 accuracy or kernel benchmark |

So the reason to spend effort on INT6 is to measure a middle point between
the easy-to-use W8 path and the denser but higher-risk W4 path. If W8 fits and
meets the memory and latency budget, this work provides no reason to replace
it with W6. If W4 meets accuracy and runs efficiently, this work provides no
reason to prefer W6. W6 is justified only if matched measurements show that
it meets the model-quality target and improves total storage, latency, or
energy enough to repay decoding and transfer overhead.

The available full-width model data does not make 6-bit instantly viable, since
the ideal W8/W6/W4 weight payloads are about 4.014/3.011/2.007 MiB, so even W4
is slightly over the nominal 2 MiB flash capacity before firmware or metadata.
The selected width-0.25, 128x128 model has not been converted and built here;
its actual fit and accuracy remain unknown. Detailed calculations and limits
are below.

## Run the Python tests

From the repository root, install the small test dependencies and run:

```bash
python3 -m pip install pytest PyYAML
python3 -m pytest -q tests
```

The tests check project configuration consistency, matching firmware/Renode
base addresses, INT6 packing and unpacking, manifest encoding metadata, and
packed-weight storage calculations for 4, 6, and 8 bits. They also double check the
quantization sweep's inclusion of W4/W6/W8, transfer sensitivity arithmetic,
and the case where modeled transfer can exceed the CPU estimate. They use
checked-in artifacts; they do not run AIMET, measure model accuracy, or build
firmware.

The separate validators exercise RTL and Renode behavior. They require
Icarus Verilog or Renode, respectively.

```bash
python3 scripts/validate_phase4.py
python3 scripts/validate_phase4_renode.py
```

The model-weight RTL bench uses `$readmemh`, so run it from `tflm_project/`:

```bash
cd tflm_project
iverilog -g2012 -s tb_model_weights -o /tmp/model_weights_tb \
  rtl/design_a_unpack.sv rtl/design_a_fused_mac_lane.sv \
  rtl/design_a_top.sv rtl/tb_model_weights.sv
vvp /tmp/model_weights_tb
```

## Why compare 4, 6, and 8 bits?

The checked-in INT6 manifest contains 4,209,088 weights from the archived
MobileNetV1 width-1.0, 224x224 artifact. Its ideal packed weight sizes are:

| Weight format | Packed bytes | Binary MiB | Storage change vs W8 |
| --- | ---: | ---: | ---: |
| W8 | 4,209,088 | 4.014 | baseline |
| W6 | 3,156,816 | 3.011 | 25% fewer weight bytes |
| W4 | 2,104,544 | 2.007 | 50% fewer weight bytes |

These are weight payloads only. Against the described 2 MiB QuickFeather flash capacity
used by the repository's analytical report, even this ideal W4 payload is slightly too large.
Therefore this archived full-width example does not show that W6 or W4 fits the target. The
selected width-0.25, 128x128 configuration has no checked-in reduced model or
firmware ELF yet, so its fit is unmeasured.

W8 does not inherently fail on a microcontroller, because it can be preferable
because byte weights are straightforward to store, move, and consume with
existing kernels and int8 NPUs. W8 becomes a problem when the chosen model's
weights exceed the device's available flash or when weight reads dominate
energy or latency. W6 saves one quarter of the weight payload relative to W8,
while W4 halves it. 

INT6 is useful as an intermediate experiment: it tests whether a moderate
storage reduction can justify custom packing and decoding before accepting
the larger quantization step of W4. It is not a native Cortex-M4 arithmetic
width. The Cortex-M4 DSP instructions operate on byte and halfword lanes; the
current accelerator explicitly unpacks four 6-bit weights from three bytes.
The extra packing and decode work could erase memory or compute gains, which
is why the project measures the kernel and transfer path separately.

W4 has simpler storage alignment: two nibbles fit in one byte, while four
INT6 values occupy three bytes. That makes W4 extraction boundaries simpler,
but it does not give the Cortex-M4 a native 4-bit MAC since Cortex-M4 only supports int16 and int32 MAC operations. [What do other chips support]
Values still need to be extracted, sign-extended, and arranged into lanes supported by the multiply
instructions. Alignment alone does not establish a lower instruction count
or faster kernel. This repository has no comparable optimized W4 kernel or
W4 RTL result; a fair answer requires compiling and benchmarking matched W4,
W6, and W8 kernels on the same target.

Capotondi et al., *CMix-NN: Mixed Low-Precision CNN Library for Memory-Constrained Edge Devices* describes
mixed 8-, 4-, and 2-bit operands on Cortex-M-class devices and is relevant
evidence that software sub-byte kernels can be engineered. The limitations of this reference are that it does not cover
INT6. Its MobileNet results report that homogeneous W4A4 can have much
lower Top-1 accuracy than its selected mixed-precision configurations; this
shows why 4-bit accuracy must be measured per model and layer policy. This paper supports the testing of INT4 weights
[IEEE paper](https://ieeexplore.ieee.org/document/9049084) ·
[author manuscript](https://iris.unimore.it/bitstream/11380/1227269/2/CMix-NN_Mixed_Low-Precision_CNN_Library_for_Memory-Constrained_Edge_Devices.pdf)

## What the measurements mean

The repository reports several different kinds of evidence; they should not
be read as one end-to-end latency number:

- **Instruction counts and cycle estimates** come from compiled Cortex-M4
  kernels and analytical instruction-cost assumptions. The available ARM
  instruction table assumes zero wait states, and some branch/unpack costs and
  configured clocks are still unresolved. Renode checks functional behavior;
  it is not cycle-accurate Cortex-M4 silicon timing.
- **RTL and Renode checks** validate selected dot-product vectors and modeled
  peripheral transactions. The microbenchmark log records 90 matching Renode
  peripheral accesses, but per-call access timing and physical bus latency
  have not been established.
- **The transfer-time script** is a sensitivity calculation, not a bus or
  hardware simulation. It assumes 8 call-control accesses plus two modeled
  accesses per four-term group, an assumed 10 MHz Wishbone clock, and 1, 3,
  or 5 Wishbone cycles per access. Only the 1-cycle case is an optimistic
  lower-bound scenario; 3 and 5 are scenarios. CPU times are analytical loop
  estimates. The model excludes FPGA compute time, driver/setup work, and
  additional stalls.

Selected output from `python3 scripts/simulate_transfer_wallclock.py`:

| Dot-product terms K | CPU W8 estimate (µs) | CPU W6A8 estimate (µs) | Modeled transfer floor at 1 cycle/access (µs) | Transfer scenario at 3 cycles/access (µs) |
| ---: | ---: | ---: | ---: | ---: |
| 9 | 0.638–0.712 | 0.874–0.949 | 1.400 | 4.200 |
| 27 | 1.488–1.662 | 2.039–2.214 | 2.200 | 6.600 |
| 512 | 27.200–30.400 | 37.280–40.480 | 26.400 | 79.200 |
| 1,024 | 54.400–60.800 | 74.560–80.960 | 52.000 | 156.000 |

At K=1,024, even the optimistic transfer-only floor is about as long as the
estimated W8 CPU loop, before FPGA computation or driver overhead. At three
cycles per modeled access, transfer alone exceeds either CPU estimate. This
supports the concern that moving operands can erase an arithmetic speedup; it
does not predict actual board latency. Exact bridge ACK/read/write/setup
latencies, batching behavior, and configured clocks are needed for that.
Reproduce the table with:

```bash
python3 scripts/simulate_transfer_wallclock.py
```

## Power, W6A8, and workload scope

Power has been considered in the analytical model, but this checkout contains
no per-kernel or whole-inference board power measurement. It records EOS S3
CoreMark reference current and derives CPU energy-per-cycle values from those
conditions. Those reference values are not measurements of these kernels.
FPGA dynamic energy, bridge-transfer energy, flash-read energy, and CPU stall
power are unknown, so absolute accelerator energy and battery-life gains
cannot be claimed. A hardware result should measure synchronized rail power
and inference duration for matched inputs, then report energy per inference
for CPU-only and accelerator runs. This is a core limitation, I really need to 
get some actual hardware measurements.

W6A8 is the current experiment: only weights are packed to 6 bits, while
activations remain 8-bit. This avoids sub-byte activation storage and keeps
the activation side aligned with byte-oriented software and current int8
accelerator interfaces. This is supported by the paper reference Capotondi as
mixed precision configurations had higher accuracy and are more likely to be used in actual use cases.
It still requires the weight decoder and does not
mean that the full layer pipeline is complete or bit-exact: offset correction since
bias, per-channel requantization, and activation functions also matter.

The model under study is MobileNetV1, a CNN. The four-lane dot-product unit
itself is a general vector operation and could also serve dense layers, but
the current measurements do not establish dense-network performance. CNN
cost depends on layer shape: depthwise layers have short dot products and can
be dominated by call overhead; pointwise convolutions behave much like dense
channel products and provide longer dot products; activation reuse and
spatial output count also affect whole-layer cost. The listed K values are
representative dot-product lengths, not whole-network timings.

## Comparison with an MCU NPU

Nordic's current Axon documentation says the nRF54LM20B NPU targets quantized
INT8 models and supports common CNN operations including convolution and
fully connected layers. Nordic publishes a Visual Wake Words MobileNetV1
0.25x result of 14.4 ms and 121 µJ on Axon, compared with 223 ms on its 128 MHz
Cortex-M33 CPU. Those are Nordic's measurements for its platform and
workload, not an apples-to-apples comparison with this EOS S3 Renode project.
The comparison matters because an available INT8 NPU can be the better choice
when the model maps to its supported operators; this repository's W6A8
accelerator is a custom-RTL study for a different target and has not shown a
system-level win over such an NPU. To actually compare, I would need to measure the 
power draw and hardware requirements of having an NPU, compared to having a generic CPU and FPGA configuration.
[Nordic Axon benchmarks](https://www.nordicsemi.com/Products/Technologies/Edge-AI/Axon-NPU?lang=en) ·
[nRF54LM20B Axon specification](https://docs.nordicsemi.com/r/bundle/ps_nrf54lm20a/page/axons.html?contentId=Pz~24MzWH~Qnh7IkYi65Nw)

## Scope and known limitations

- The checked-in manifest and 4/6/8-bit storage comparison describe the
  archived width-1.0, 224x224 model. The selected width-0.25, 128x128 model
  does not have a checked-in converted model or ELF.
- Quantization scripts use a dummy calibration/input path unless replaced
  with a representative dataset. Logit divergence and weight MAE/MSE from
  that path are not validation accuracy.
- The manifest's AIMET weights use asymmetric affine offsets. The current
  raw signed INT6 dot-product RTL sign-extends codes and does not implement
  the complete affine layer pipeline. Matching packed codes alone does not
  establish end-to-end model equivalence.
- Absolute latency, board power, energy per inference, FPGA resource fit on
  EOS S3, and a measured W4 accuracy/performance point remain open.

## Project layout

- `tests/` contains the maintained Python checks.
- `config/` holds the selected project configuration and analytical cost/energy
  inputs.
- `scripts/` contains report generation, validators, and analysis tools.
- `results/` stores generated analytical reports and validation artifacts.
- `docs/` contains encoding, kernel, source, status, and open-question notes.
- `tflm_project/tools/quantization/` contains AIMET/model conversion tools;
  `tools/encoding/` contains packing and manifest analysis utilities.
- `tflm_project/src/`, `include/`, and `build/firmware/` contain firmware
  sources, headers, and build outputs.
- `tflm_project/mobilenet_inference/`, `rtl/`, and `benchmarks/` contain the
  Renode platform, RTL, testbenches, and benchmark harnesses.
- `tflm_project/models_v1*`, `tflite_v1/`, and `results_v1/` contain archived
  model artifacts and quantization results.
