# INT6 Quantization and Renode Validation

This repository studies packed INT6 weights and a four-lane dot-product
accelerator. The initial CPU target was EOS S3 / Cortex-M4; the current
CPU–FPGA transfer comparison uses ZedBoard / Zynq-7000 because published
bridge-throughput measurements are available. The model workload is
MobileNetV1, and the current quantization target is **W6A8**: 6-bit weights
and 8-bit activations. INT6 is an experimental point in the storage/accuracy
trade-off, not a native arithmetic width for either CPU.

## Project timeline: EOS S3 to Zynq-7000

| When | Stage | What changed and why | Evidence and boundary |
| --- | --- | --- | --- |
| **2026-08-31** | Initial EOS S3 / Renode concept | The repository began with the hypothesis that hardware could accelerate packed-INT6 translation for a MobileNet workload. Renode and Verilog were the initial evaluation tools. | [Initial repository commit](https://github.com/frederick-g-lu/INT6-Quantization-Effectiveness-Validation-using-Renode/commit/d6d7f1bdf113f2a168bc23f30e8a9620f6f68444) · [Renode simulation files added](https://github.com/frederick-g-lu/INT6-Quantization-Effectiveness-Validation-using-Renode/commit/a896fe3f8a7727df7f39b254a61537f0e915cfae) |
| **EOS S3 investigation** | Cortex-M4 CPU plus QuickLogic fabric | The study examined software W6 unpacking versus FPGA unpacking/MAC. EOS S3 documentation provides a 10 MHz maximum C40 Wishbone clock, but no public measured completed-access latency was found; therefore transfer cost could not be grounded in measured bridge behavior. | The clock limit is not an access-time measurement. The documented constraints and remaining unknowns are summarized in the [EOS S3 transfer discussion](#published-zynq-7000-and-cyclone-v-transfer-measurements). |
| **2026-12-17–18** | Pivot to ZedBoard / Zynq-7000 as the comparison platform | We shifted the transfer study to Zynq because public empirical GP1 CPU↔FPGA throughput data are available. These provide a measured-rate basis for transfer projections that EOS S3 lacked. | [Transcribed Zynq/Cyclone V measurements](results/cross_board_transfer_measurements.json) and [derived model-weight projections](results/cross_board_weight_transfer_projection.json). The reported measurements are from the cited study, not measurements of this project's accelerator. |
| **2026-12-20** | Zynq Renode validation and microbenchmarks | The ZedBoard model passed functional INT6 peripheral checks. Follow-up bare-metal tests compare CPU INT8 with a modeled peripheral path and software CPU W6 with the same packed W6 data sent to that peripheral. | [Functional results](results/zynq_renode.json), [INT8/peripheral instruction counts](results/zynq_cpu_fpga_instruction_counts.json), and [matched W6 comparison](results/zynq_cpu_w6_vs_fpga_w6.json). These provide Renode virtual-time evidence and explicit timing scenarios, not physical-board inference measurements. |

The pivot changes the **platform used to study transfer costs**, not the
research hypothesis or the evidentiary standard. Zynq's published bandwidth
makes a transfer projection possible. The matched W6 Renode test below gives
an optimistic projected advantage under explicit assumptions, but no
physical-board CPU-W6 versus FPGA-W6 timing has been measured.

**Current decision:** W6 FPGA offload is **worth pursuing as a focused
hardware-validation experiment, but not yet as a deployment choice**. The
optimistic Renode-based timing model favors offload at the tested dot-product
sizes, but the Renode peripheral has zero service delay and the transfer and
PL timing inputs are assumptions or extrapolations. A synthesized accelerator
and matched on-board timing are still required to establish a real advantage.

This project was performed in an Arch Linux environment with a NVIDIA 3050.

## Why study INT6?

INT6 is an experimental middle point between byte-oriented W8 and denser W4.
The question is whether W6's storage and transfer savings justify its
software decoding or custom fused unpack-and-MAC work. The measurements below
do not establish that INT6 is required, optimal, or faster; the detailed
quality, storage, and hardware trade-offs are presented with their evidence.

## Run the Python tests

From the repository root, install the small test dependencies and run:

```bash
python3 -m pip install pytest PyYAML
python3 -m pytest -q tests
```

The tests check project configuration consistency, matching firmware/Renode
base addresses, INT6 packing and unpacking, manifest encoding metadata, and
packed-weight storage calculations for 4, 6, and 8 bits. They also guard the
quantization sweep's inclusion of W4/W6/W8, transfer sensitivity arithmetic,
and the case where modeled transfer can exceed the CPU estimate. They use
checked-in artifacts; they do not run AIMET, measure model accuracy, or build
firmware.

The separate validators exercise RTL and Renode behavior. They require
Icarus Verilog or Renode, respectively:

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

No bit width is universally best. The choice trades model storage and weight
traffic against quantization error and the work needed to unpack values for
the multiply-accumulate kernel.

The checked-in INT6 manifest contains 4,209,088 weights from the archived
MobileNetV1 width-1.0, 224x224 artifact. Its ideal packed weight sizes are:

| Weight format | Packed bytes | Binary MiB | Storage change vs W8 |
| --- | ---: | ---: | ---: |
| W8 | 4,209,088 | 4.014 | baseline |
| W6 | 3,156,816 | 3.011 | 25% fewer weight bytes |
| W4 | 2,104,544 | 2.007 | 50% fewer weight bytes |

These are weight payloads only: they exclude encodings, model metadata,
activations, firmware, and alignment or container overhead. Against the
nominal 2 MiB QuickFeather flash capacity used by the repository's analytical
report, even this ideal W4 payload is slightly too large. Therefore this
archived full-width example does not show that W6 or W4 fits the target. The
selected width-0.25, 128x128 configuration has no checked-in reduced model or
firmware ELF yet, so its fit is unmeasured.

W8 does **not** inherently fail on a microcontroller. It can be preferable
because byte weights are straightforward to store, move, and consume with
existing kernels and INT8 NPUs. W8 becomes a problem when the chosen model's
weights exceed the device's available flash or when weight reads dominate
energy or latency. W6 saves one quarter of the weight payload relative to W8,
while W4 halves it. The repository has no real validation-set result showing
that W4 loses too much accuracy, so that common trade-off is a hypothesis to
measure here, not a result.

INT6 is useful as an intermediate experiment: it tests whether a moderate
storage reduction can justify custom packing and decoding before accepting
the larger quantization step of W4. On the task-specific Imagenette QAT run,
W6 retained 96.8% test top-1 versus 98.1% at W8 and 94.4% at W4. It is not a
native Cortex-M4 arithmetic width. The Cortex-M4 DSP instructions operate on
byte and halfword lanes; the FPGA primitive now centers and multiplies four
packed affine W6/A8 pairs. The extra packing, bridge, and decode work could
erase memory or compute gains, which is why kernel and transfer cost must be
measured separately.

W4 has simpler storage alignment: two nibbles fit in one byte, while four INT6 values occupy three bytes. That makes W4 extraction boundaries simpler, but it does not give the Cortex-M4 a native 4-bit MAC since Cortex-M4 only supports INT16 and INT32 MAC operations. Other edge targets are similar. Cortex-M55/M85 (Helium) and the Ethos-U55 NPU provide INT8 and INT16 MACs, Arm NEON dot-product instructions and x86 VNNI operate on INT8 and INT16, and fixed-function accelerators such as the Coral Edge TPU and Hailo-8 are built around INT8. None of these provides a native int6 MAC. Native INT4 tensor-core operations exist only on some GPU and NPU classes: NVIDIA's Turing generation supports INT4 (and INT1) through mma.sync, and Ampere-class parts such as Jetson Orin inherit this path. However, Hopper's tensor-core precisions are FP64, TF32, BF16, FP16, FP8, and INT8, so INT4 is absent there, and Blackwell adds FP6 and FP4 instead. On most edge hardware, W4 and W6 are therefore storage formats whose values must be unpacked into INT8 or INT16 lanes before multiplication. Values still need to be extracted, sign-extended, and arranged into lanes supported by the multiply instructions. Alignment alone does not establish a lower instruction count or faster kernel. This repository has no comparable optimized W4 kernel; a fair runtime answer requires compiling and benchmarking matched W4, W6, and W8 kernels on the same target.

Wang, L. et al. Ladder: Enabling Efficient Low-Precision Deep Learning Computing through Hardware-aware Tensor Transformation (OSDI '24 slides; shows Ampere INT8/4/2 IMMA and Blackwell FP6/FP4). https://usenix.org/system/files/osdi24_slides-wang-lei.pdf

Arm. Cortex-M55 and Ethos-U55 Processors: Extending the Performance of Arm's ML Portfolio for Endpoint Devices. https://developer.arm.com/community/arm-community-blogs/b/architectures-and-processors-blog/posts/cortex-m55-and-ethos-u55-processors-extending-the-performance-of-arm-ml-portfolio-for-endpoint-devices

Altium. 10 Leading Components for Edge Computing (Coral Edge TPU 4 TOPS; Hailo-8 26 TOPS). https://resources.altium.com/p/leading-components-edge-computing

The paper linked by the question is Capotondi et al., *CMix-NN: Mixed
Low-Precision CNN Library for Memory-Constrained Edge Devices*. It describes
mixed 8-, 4-, and 2-bit operands on Cortex-M-class devices and is relevant
evidence that software sub-byte kernels can be engineered. It does not study
INT6, and it is not the power-of-two quantization paper described in the
question. Its MobileNet results report that homogeneous W4A4 can have much
lower Top-1 accuracy than its selected mixed-precision configurations; this
shows why 4-bit accuracy must be measured per model and layer policy. It
supports testing W4 but does not establish this repository's W4 accuracy or
performance.
[IEEE paper](https://ieeexplore.ieee.org/document/9049084) ·
[author manuscript](https://iris.unimore.it/bitstream/11380/1227269/2/CMix-NN_Mixed_Low-Precision_CNN_Library_for_Memory-Constrained_Edge_Devices.pdf)

Kurtic, E. et al. "Give Me BF16 or Give Me Death"? Accuracy-Performance Trade-Offs in LLM Quantization. arXiv:2411.02355. https://arxiv.org/abs/2411.02355

This paper mentions that accuracy is actually not decreased significantly if the quantization is correctly tuned at an INT4 level.
INT6 is not mentioned in this paper I think.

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
for CPU-only and accelerator runs.

W6A8 is the current experiment: only weights are packed to 6 bits, while
activations remain 8-bit. This avoids sub-byte activation storage and keeps
the activation side aligned with byte-oriented software and current INT8
accelerator interfaces. It still requires the weight decoder and does not
mean that the full layer pipeline is complete or bit-exact: offset correction,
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
system-level win over such an NPU.
[Nordic Axon benchmarks](https://www.nordicsemi.com/Products/Technologies/Edge-AI/Axon-NPU?lang=en) ·
[nRF54LM20B Axon specification](https://docs.nordicsemi.com/r/bundle/ps_nrf54lm20a/page/axons.html?contentId=Pz~24MzWH~Qnh7IkYi65Nw)

## Current research results: W4/W6/W8, FPGA support, and vision platform

### Task-specific QAT results

The comparable software experiment is task-specific QAT on MobileNetV1 for a
closed-set ten-class Imagenette classification task. It is a quantization
method check, not a surface-defect result and not embedded inference. Each
format used the same 2,000-image training partition, 200-image activation
calibration subset, and disjoint 1,000-image validation and test partitions.
The QAT models used per-output-channel affine weight quantization, static
per-tensor A8 activation quantization, and the same training setup.

| Format | Weight payload | Saved vs W8 | Independent test top-1 | Difference from FP32 teacher (99.0%) | What it demonstrates |
| --- | ---: | ---: | ---: | ---: | --- |
| W8A8 | 3,195,328 B | baseline | 98.1% (981/1,000) | -0.9 percentage points | Best quantized accuracy here; largest payload and simplest byte representation |
| **W6A8** | **2,396,496 B** | **25%** | **96.8% (968/1,000)** | **-2.2 points** | Intermediate storage/quality point; meets an illustrative 2.5 MB payload and 96% accuracy gate |
| W4A8 | 1,597,664 B | 50% | 94.4% (944/1,000) | -4.6 points | Smallest payload; fails that illustrative 96% gate |

The illustrative 2.5 MB and 96% gates were selected after seeing these
results. They show one possible W6 niche, not a preregistered or production
requirement. Repeat with multiple seeds and a representative dataset before
claiming generality. The result establishes software fake-quant accuracy and
weight payload only. It does not establish MCU/FPGA latency, power, energy,
line-rate capability, or defect recall. Full counts and run metadata are in
[`task_qat_w4_w6_w8_results.json`](tflm_project/results_v1/task_qat_w4_w6_w8/task_qat_w4_w6_w8_results.json),
and the sample manifest is in
[`task_qat_run_manifest.json`](tflm_project/results_v1/task_qat_w4_w6_w8/task_qat_run_manifest.json).
The older PTQ result is separately corrected in
[`docs/W4_W6_QAT_DEBUGGING.md`](docs/W4_W6_QAT_DEBUGGING.md); its large W6/W4
quality loss is not the QAT result in the table above.

The legacy PTQ checkpoint originally appeared to score only 28.6% at W6
because predictions were compared against all 1,000 ImageNet labels although
the sample contained only ten Imagenette classes. Restricting argmax to those
ten classes fixes the task metric, but W6 PTQ still loses substantial quality; this post-training quality loss
remained substantial. This diagnostic is separate from the later ten-class QAT model above.

| Legacy model | All 1,000 ImageNet labels | Closed-set Imagenette 10 labels |
| --- | ---: | ---: |
| FP32 | 71.7% (717/1,000) | 98.5% (985/1,000) |
| W8A8 PTQ | 71.7% (717/1,000) | 98.4% (984/1,000) |
| W6A8 PTQ | 28.6% (286/1,000) | 70.3% (703/1,000) |
| W4A8 PTQ | 0.0% (0/1,000) | 9.9% (99/1,000) |

### A concrete capacity-cliff use case: inline surface-defect inspection

Consider batch-one segmentation or detection on steel strip, battery
electrode foil, or printed film. A camera and local accelerator inspect each
line/frame before the material reaches a reject or marking point. Weight
storage can matter when weights must stay in local memory to avoid external
memory traffic and its latency/energy variability. A useful W6 case exists
only if task-trained W6 preserves the required defect recall, W8 exceeds the
chosen local weight budget, and W4 fails a predefined quality gate.

An illustrative four-million-parameter model with a 3.5 MB weight budget
gives this capacity example (payload only, excluding scales, zero points,
padding, activations, firmware, and workspace):

| Weight format | Ideal packed weights | Fits 3.5 MB budget? | Expected role (must be measured on defects) |
| --- | ---: | --- | --- |
| W8 | 4.0 MB | No | Accuracy reference; spills beyond this assumed budget |
| **W6** | **3.0 MB** | **Yes** | Candidate if it passes the defect-recall requirement |
| W4 | 2.0 MB | Yes | Candidate if aggressive quantization still meets recall |

This arithmetic illustrates a possible cliff, not a measured model or device
allocation. In a real study, set a recall drop limit before training, test
across held-out production lots and lighting shifts, and report per-class
recall, false rejects, p99 latency, jitter, sustained throughput, and joules
per inspected unit. The public [NEU surface-defect dataset](https://faculty.neu.edu.cn/songkechen/zh_CN/zdylm/263270/list/index.htm)
contains 1,800 grayscale 200x200 images over six defect classes and is a
starting point, but does not provide production-lot diversity. The archive
was not present in this workspace and the external download host could not be
resolved from this environment, so no defect model accuracy, recall, or
quantization result is reported. This session produced **no W4/W6/W8
surface-defect accuracy or recall results**. The use case is motivation and
an experiment design, not evidence of defect-task feasibility.

For an example 8,192-pixel monochrome sensor sampled at 20,000 lines/s, one
byte/pixel implies 163.84 MB/s raw ingress. Camera pixels should enter the
capture/FPGA pipeline directly; the CPU-to-FPGA bridge rates below are not a
replacement for a camera ingress interface. A high-rate Camera Link or
CoaXPress sensor may need an external frame-grabber or interface card.

### Board choice for camera and local-memory experiments

Use the **ZedBoard / Zynq-7000 as the first physical prototype**. It already
has published PS-to-PL and PL-to-PS transfer measurements, so measuring the
same path with the project accelerator can validate the transfer model against
the exact board/interconnect family used in the cited work. The ZedBoard has
512 MB DDR3 and an LPC FMC connector ([board guide](https://digilent.com/reference/_media/zedboard%3Azedboard_ug.pdf#page=4)).
The [Digilent FMC-Pcam adapter](https://digilent.com/shop/fmc-pcam-adapter/)
supports the ZedBoard and provides MIPI CSI-2 compatible camera connectors.
This gives a documented camera route while keeping the bridge-measurement
platform central. The DDR3 is off-chip board memory: it is ample for model
weights and frame buffers, but cannot prove on-chip residency or its energy
benefit. Camera model, lane rate, timing constraints, and software support
still need verification. An industrial Camera Link/CoaXPress line-scan camera
may require a separate FMC capture card.

The **Kria KV260 is a later option** if the workload needs more PL resources or
a convenient supported vision application flow. AMD lists 4 GB DDR4, two IAS
MIPI sensor interfaces, and one Raspberry Pi camera interface in its [KV260
product details](https://docs.amd.com/r/en-US/ds986-kv260-starter-kit/Product-Details).
AMD's [Vitis camera platform documentation](https://docs.amd.com/r/en-US/ug1089-kv260-starter-kit/Vitis-Platforms)
describes a MIPI receive path to the ISP; its [smart-camera tutorial](https://xilinx.github.io/kria-apps-docs/kv260/2022.1/build/html/docs/smartcamera/docs/introduction.html)
documents the CSI-2 receive pipeline. Its 4 GB DDR4 is also off-chip. No
ZedBoard, KV260, or camera was tested in this session; no live frame-ingress
test was performed.

| Platform | Local memory and ingress evidence | Research role and limitation |
| --- | --- | --- |
| EOS S3 / QuickFeather | 64 Kibit fabric RAM (8 KiB); TRM C40 Wishbone clock max 10 MHz | Useful for small decoder and bridge experiments; not large model storage or a high-rate camera path. No measured completed Wishbone latency found. |
| **ZedBoard / Zynq-7000** | Empirical 2 MiB GP1 rates below; 512 MB DDR3 and one LPC FMC ([board guide](https://digilent.com/reference/_media/zedboard%3Azedboard_ug.pdf#page=4)); FMC-Pcam provides a MIPI CSI-2 camera path ([adapter](https://digilent.com/shop/fmc-pcam-adapter/)) | Best immediate prototype: it anchors CPU-FPGA transfer validation to published data and has a camera expansion path. Requires an adapter and suitable camera; DDR3 is external, not FPGA BRAM. |
| Kria KV260 | 4 GB board DDR4, 144 BRAM blocks, 64 UltraRAM blocks, two IAS MIPI plus one Raspberry Pi camera interface; [AMD DS986](https://docs.amd.com/r/en-US/ds986-kv260-starter-kit/Product-Details) | Follow-on vision platform if the workload needs a convenient sensor flow or more PL capacity. DDR is off-chip; quantify actual allocated on-chip memory separately. |
| AMD Versal AI Edge | AMD lists 4 MB on-chip accelerator RAM ([product information](https://www.amd.com/en/products/adaptive-socs-and-fpgas/versal/ai-edge-series.html)) | Potential W6 capacity/quality study, subject to memory partitioning, activation buffers, timing closure, power, and cost. |
| Hailo-8 NPU | Vendor positions it for vision acceleration and lists INT4 support ([product details](https://www.microchip.com/en-us/product/hailo-8)) | Important fixed-NPU alternative: if it supports the model and W4 meets recall, custom W6 may not justify its added complexity. Compare on the same data and measured board power. |
| Nordic nRF54LM20B Axon NPU | Published Visual Wake Words MobileNetV1 0.25x result: 14.4 ms and 121 µJ ([Nordic benchmark](https://www.nordicsemi.com/Products/Technologies/Edge-AI/Axon-NPU?lang=en)) | Useful wearable/NPU comparison, but not an industrial line-scan comparison; the model and ingress workload differ. |

### Published Zynq-7000 and Cyclone V transfer measurements

The public empirical data are from Molanes et al.'s processor-FPGA
communication study and its [Zynq-7000 measurement repository](https://github.com/UviDTE-FPSoC/Zynq7000-time-measurements)
and [Cyclone V repository](https://github.com/UviDTE-FPSoC/CycloneVSoC-time-measurements).
The project transcribed the 2 MiB workbook points. The reported benchmark
uses CPU `memcpy`, bare-metal configurations with cache off, a 150 MHz FPGA
clock, and a mean over 100 repetitions per the source methodology.

| Board / path | CPU → FPGA write | FPGA → CPU read | Workbook measurement point |
| --- | ---: | ---: | --- |
| ZedBoard / Zynq-7000 32-bit GP1 PS-PL | **33.194 MB/s** | **40.214 MB/s** | 2 MiB, source workbook `Zynq7000_HPS-FPGA.xlsx`, sheet `Hoja1` |
| DE1-SoC / Cyclone V HP32 Board 1 | 31.084 MB/s | 45.770 MB/s | 2 MiB, `CycloneVSoC_HPS-FPGA_main_time_measurements.xlsx`, sheet `Data Board1` |
| DE1-SoC / Cyclone V HP32 Board 2 | 31.079 MB/s | 45.684 MB/s | 2 MiB, same workbook, sheet `Data Board2` |

These are empirical application-processor SoC throughput figures, not
isolated Wishbone latency or energy/byte. The source write test reports host
copy completion and must not be interpreted as proof that every byte reached
FPGA logic at precisely that instant. Cyclone V setup used 256 KiB FPGA RAM,
so whole-model figures below represent a transfer projection, not a model
resident in that RAM. The measurements are not EOS S3 timings. For EOS S3,
QuickLogic documents the asynchronous AHB-to-Wishbone bridge and C40's 10 MHz
maximum in the [Technical Reference Manual](https://www.quicklogic.com/wp-content/uploads/2024/11/QL-S3-Technical-Reference-Manual.pdf),
but no public measured completed-access latency was located for EOS S3, nor a
per-kernel or whole-inference board power measurement, energy-per-byte figure,
or physical-board result for these quantities.

Applying the ZedBoard write rate to packed weights gives one-way startup-copy
estimates:

| Board and model | W8 transfer | W6 transfer | W4 transfer |
| --- | ---: | ---: | ---: |
| ZedBoard / Zynq-7000, archived 1,000-class model | 126.8 ms | 95.1 ms | 63.4 ms |
| ZedBoard / Zynq-7000, ten-class QAT model | 96.3 ms | 72.2 ms | 48.1 ms |
| DE1-SoC / Cyclone V Board 1, archived model | 135.4 ms | 101.6 ms | 67.7 ms |
| DE1-SoC / Cyclone V Board 1, ten-class QAT model | 102.8 ms | 77.1 ms | 51.4 ms |
| DE1-SoC / Cyclone V Board 2, archived model | 135.4 ms | 101.6 ms | 67.7 ms |
| DE1-SoC / Cyclone V Board 2, ten-class QAT model | 102.8 ms | 77.1 ms | 51.4 ms |

These projections divide model payload by the measured 33.194 MB/s rate. The
rate was measured at 2 MiB; larger payloads extrapolate that throughput and
exclude compute, setup, register operations, returned activations, sync,
cache maintenance, and power. These are not a per-image cost and do not
demonstrate model-resident FPGA inference. They show that packed weights
reduce bytes moved, but do not show per-image latency or that offload beats
CPU execution.
The reproducible source data and all board/model projections are in
[`results/cross_board_transfer_measurements.json`](results/cross_board_transfer_measurements.json)
and [`results/cross_board_weight_transfer_projection.json`](results/cross_board_weight_transfer_projection.json),
generated by `python3 scripts/project_weight_transfer_from_public_rates.py`.

The ZedBoard Renode functional test passes all 64 raw INT6 translation codes
and six MobileNet-shaped dot-product golden vectors. This system-bus-driven
test is separate from the CPU benchmark below. See
[`results/zynq_renode.json`](results/zynq_renode.json) and
[`scripts/validate_zynq_renode.py`](scripts/validate_zynq_renode.py).

#### Matched Cortex-A9 instruction-count experiment

Renode 1.17.1 ran bare-metal Cortex-A9 firmware on its ZedBoard model. A small
scalar C harness used identical deterministic signed weights and activations
for a CPU INT8 dot product and a CPU-plus-modeled-INT6 path. It checked both
results against an independent integer reference for K=9, 27, 512, and 1,024;
all outputs matched across three runs per implementation and shape. CPU hooks
pause at the operation boundaries, and the reported count is the delta of
Renode's `sysbus.cpu GetCurrentInstructionsCount`. Counts are identical over
the three runs:

| Dot-product terms K | CPU scalar INT8 instructions | CPU + PythonPeripheral INT6 instructions | Reference accumulator |
| ---: | ---: | ---: | ---: |
| 9 | 72 | 300 | 21 |
| 27 | 198 | 730 | 23 |
| 512 | 4,105 | 12,575 | -30 |
| 1,024 | 8,201 | 25,119 | 33 |

These are **simulated CPU instruction counts**, not processor cycles or
elapsed time. The INT6 firmware counts CPU-side packing, data copying, and
register/control work; the Python peripheral computes synchronously with no
modeled service delay, and that host-side computation is not included in the
CPU instruction counter. The CPU-plus-peripheral path uses 3.1–4.2 times as
many CPU instructions as the scalar INT8 path at these shapes. The INT8 loop
is not a full inference or an optimized NEON kernel. The signed synthetic
vectors also do not exercise the exported affine quantization zero points,
requantization, or network control flow.

**Finding for this INT8-versus-peripheral prototype:** the path is not worth
pursuing as implemented. Its matched outputs are correct, but CPU-side
packing, data movement, and control increase CPU instructions while the
Python-side compute has no modeled service delay. This finding applies only
to that prototype; it does not compare software CPU W6 with FPGA W6 and does
not determine physical-board latency.

The public ZedBoard GP1 measurements above remain a separate physical-board
throughput source. Dividing transfer bytes by those published rates is a
transfer projection only, not a Renode timing or a measured inference time.
The benchmark script and complete repeated-run data are
[`scripts/benchmark_zynq_instruction_counts.py`](scripts/benchmark_zynq_instruction_counts.py)
and
[`results/zynq_cpu_fpga_instruction_counts.json`](results/zynq_cpu_fpga_instruction_counts.json).
The model files are Renode's published
[ZedBoard platform](https://github.com/renode/renode/blob/master/platforms/boards/zedboard.repl)
and [Zynq-7000 platform](https://github.com/renode/renode/blob/master/platforms/cpus/zynq-7000.repl);
the [Renode monitor reference](https://renode.readthedocs.io/en/latest/basic/monitor-syntax.html)
documents the emulation-object command interface used to inspect the CPU.
Reproduce the functional and instruction-count checks with:

```bash
python3 scripts/validate_zynq_renode.py
python3 scripts/benchmark_zynq_instruction_counts.py
```

#### Zynq trade-off: CPU W8/W6/W4 versus W6 FPGA offload

The relevant CPU baseline for the FPGA proposal is **software CPU W6A8**, not
CPU W8A8: software unpacks W6 weights and performs the MAC on the CPU. The
FPGA hypothesis is to move those unpack and MAC operations into programmable
logic while evaluating the same W6A8 model. This offload is worthwhile only
if the reduction in CPU-side work repays transfers, setup, and FPGA compute.
The measured QAT table above gives the software model-quality and payload
points for the CPU formats:

| Execution path | Task-QAT W6/W8/W4 evidence | Potential benefit | Main cost or unresolved question |
| --- | --- | --- | --- |
| CPU W8A8 | W8: 3,195,328 B; 98.1% test top-1 | Highest quantized score here; byte-aligned weights and simplest CPU path | Largest payload and CPU-to-FPGA transfer if offloaded |
| CPU W6A8 (software unpack + MAC) | W6: 2,396,496 B; 96.8% | 25% smaller than W8 and passes the illustrative 96% quality gate; no FPGA bridge needed | CPU must decode packed weights; no physical-board CPU-W6 timing is available |
| CPU W4A8 | W4: 1,597,664 B; 94.4% | Half the W8 payload and smallest of these three models | Below the illustrative 96% gate; no optimized CPU W4 kernel or matched runtime result |
| FPGA W6 unpack only, then CPU MAC | Same W6 model is the target | Could move bit extraction off the CPU | CPU still performs the MAC; if expanded W8 weights must be returned to the PS, the path adds traffic and transactions. No Zynq implementation or end-to-end result exists |
| FPGA fused W6 unpack + MAC | The affine four-lane RTL primitive passed 1,001 reference vectors; this is not full-network validation | Only compared offload path that could remove both CPU unpack and CPU MAC work | Must move operands/results, pay setup/synchronization and FPGA compute, and implement all layer operations. No placed-and-routed Zynq accelerator or total latency/energy result exists |

The FPGA's intended advantage over CPU W6 is **offloading both software
unpacking and MAC work**. Unpack-only offload leaves CPU MAC work in place and
can expand the data crossing back to the PS; fused unpack-and-MAC is the
stronger architecture to test. The RTL primitive's arithmetic validation
establishes neither its clock rate nor its system-level performance.

##### Matched CPU W6 versus FPGA W6 Renode test

The new test starts both paths from the **same prepacked signed W6 weights and
signed A8 activations**. The CPU path unpacks W6 and performs the MAC in
compiled Cortex-A9 software. The FPGA path passes those preloaded buffer
addresses and the group count to the ZedBoard PythonPeripheral model, which
reads the operands over Renode's system bus and performs the fused dot product.
This does not emulate GP1 transfer latency; that is projected separately
below. The vectors are synthetic signed operands, not the exported unsigned
affine QAT model, and omit zero points, bias, requantization, and network
control flow. Each operation was repeated three times at K=9, 27, 512, and
1,024; all 24 outputs matched the independent integer reference.

The CPU and PS-side times below are Renode global-timer virtual-time deltas
at the platform's configured 433.333333 MHz timer frequency. They are not
physical Zynq latency or cycle-accurate silicon measurements. The transfer
floor applies the published ZedBoard GP1 rates to the packed W6 weights,
padded A8 activations, and 4-byte result. The rates were measured at 2 MiB;
these benchmark payloads are only 21 B to 1,792 B, so the rate-only
calculation is a highly optimistic extrapolation that omits fixed transaction
and setup costs. The projected total additionally assumes a 100 MHz PL clock
and one cycle per four-term MAC group. Neither PL assumption is validated by
the current RTL primitive or a placed-and-routed design.

| K terms | CPU W6 instructions / Renode µs | FPGA PS instructions / Renode µs | W6 + padded A8 input bytes | GP1 transfer-only floor µs | Projected total µs¹ |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 9 | 156 / 1.56 | 23 / 0.23 | 21 | 0.73 | 0.99 |
| 27 | 354 / 3.54 | 24 / 0.24 | 49 | 1.58 | 1.89 |
| 512 | 6,283 / 62.83 | 24 / 0.24 | 896 | 27.09 | 28.61 |
| 1,024 | 12,555 / 125.55 | 24 / 0.24 | 1,792 | 54.09 | 56.89 |

¹ Projected total = FPGA-path PS virtual time + bandwidth-only transfer
floor + assumed PL compute time. With weights assumed resident for 1,000
inferences, the corresponding projected totals are 0.72, 1.25, 17.06, and
33.77 µs. This residency scenario assumes local weight storage and does not
describe the current Renode peripheral's memory architecture.

The short PS-side FPGA times exclude accelerator service time: the Python
peripheral executes synchronously and consumes zero modeled virtual time.
The FPGA model also reports 7 operand-byte reads per four-term group
(3 packed-weight bytes plus 4 activation bytes); the test checks this count
alongside output correctness. The CPU instruction and timer values therefore
measure the software kernel and PS command path, not equivalent complete
hardware executions. Energy and power are not modeled.

Under the favorable 100 MHz / one-cycle-per-group assumptions, the projected
offload totals are below the CPU W6 Renode virtual times at all four sizes.
This is evidence that the fused architecture merits a physical timing test,
not evidence that it is faster on Zynq: the measured-rate projection is
extrapolated by several orders of magnitude for these small payloads, and
real accelerator, transaction, synchronization, cache, and setup costs are
missing. The JSON result includes sensitivity runs at 50/100/150 MHz, 1/2/4
cycles per group, and weight-residency periods of 1/10/100/1,000 inferences.
Reproduce the test with
[`scripts/benchmark_zynq_cpu_w6_vs_fpga_w6.py`](scripts/benchmark_zynq_cpu_w6_vs_fpga_w6.py);
the raw runs and assumptions are in
[`results/zynq_cpu_w6_vs_fpga_w6.json`](results/zynq_cpu_w6_vs_fpga_w6.json).

The ZedBoard's published GP1 CPU-to-FPGA rate is 33.194 MB/s. Applying it to
the task-specific model gives one-way packed-weight startup-copy projections
of 96.3 ms for W8, 72.2 ms for W6, and 48.1 ms for W4. Thus W6 saves about
24.1 ms versus W8 for this one weight copy, but its copy is about 24.1 ms
longer than W4's. This projection moves the full W6 payload (2,396,496 B),
which is larger than the measured 2 MiB point; it extrapolates the published
rate and excludes activation/result movement, register/setup costs, compute,
cache work, and synchronization. It is a startup-copy cost only if weights
are loaded once and kept accessible to the FPGA; it must not be added as a
per-inference cost in that case. Conversely, if weights cannot remain
resident and must be streamed repeatedly, the transfer penalty repeats. CPU
W6 has no CPU-to-FPGA copy term. The published rate and its method/limits are
documented in
[`results/cross_board_transfer_measurements.json`](results/cross_board_transfer_measurements.json)
and the generated projections in
[`results/cross_board_weight_transfer_projection.json`](results/cross_board_weight_transfer_projection.json).

The earlier INT8-versus-peripheral test above is not a CPU-W6 comparison. The
matched W6 test now compares software decode-and-MAC with a fused peripheral
request, but its FPGA completion time remains modeled rather than measured.
The EOS S3/Wishbone sensitivity table elsewhere in this README uses an
assumed 10 MHz bridge and analytical Cortex-M4 costs; it is not a Zynq
performance estimate.

**Zynq conclusion:** the favorable timing scenario makes FPGA W6 worth
pursuing as a physical experiment, while software CPU W6 remains the proven,
lower-risk implementation. No physical speedup is established. The deployment
case still requires W8 to miss a predeclared storage/bandwidth budget, W4 to
miss a predeclared quality target, and a complete fused implementation to
beat CPU W6 after measured costs. The comparison to answer the hypothesis is
`T_CPU_W6` versus
`T_weight_load / N + T_activation_and_result_transfer + T_setup_and_sync +
T_FPGA_compute` over `N` inferences, with persistent weights only when the
hardware can actually retain/access them. Measure both paths on the same
Zynq board, model, input, and quality contract; the existing results do not
establish that inequality or a physical inference-time claim.

### Making the QAT model operand-compatible with the FPGA MAC

The QAT export uses unsigned affine W6 weight codes with per-output-channel
zero points and unsigned A8 activation codes with per-tensor zero points. A
signed two's-complement W6 multiplier alone cannot reproduce that exported
model. A new four-lane RTL primitive,
[`design_a_affine_fused_mac4.sv`](tflm_project/rtl/design_a_affine_fused_mac4.sv),
computes `acc += (w_code - w_zero_point) * (a_code - a_zero_point)` for four
packed weight/activation pairs. The model validator creates runtime metadata
and verifies the W6 package against the exported code arrays.

| Check | Result | Meaning |
| --- | ---: | --- |
| RTL MAC comparison against independent integer reference | 1,001/1,001 vectors passed | Arithmetic contract covers endpoint and simulator-generated vectors; Icarus simulation only |
| W6 model package | 28 layers, 3,195,328 codes, 0 mismatches | Packed export round-trips to the QAT codes |
| A8 activation boundaries in runtime metadata | 29 | Scale/zero-point records generated from stored calibration ranges |
| Exported W6 software test accuracy | 96.8% (968/1,000) | Imagenette QAT result, not hardware inference |

Reproduce these checks with:

```bash
python3 scripts/validate_affine_int6_mac.py
python3 scripts/validate_affine_w6_package.py
```

This is **operand-level model compatibility**, not a complete FPGA model
implementation. Bias addition, per-channel requantization, nonlinearities,
layer scheduling, activation-buffer movement, full-network equivalence,
place-and-route timing, board latency, and power remain unimplemented or
unmeasured. Details are stored in
[`affine_w6a8_runtime_metadata.json`](tflm_project/results_v1/task_qat_w4_w6_w8/affine_w6a8_runtime_metadata.json),
[`results/affine_int6_mac_validation.json`](results/affine_int6_mac_validation.json),
and [`results/affine_w6_package_validation.json`](results/affine_w6_package_validation.json).

## Scope and known limitations

- The checked-in manifest and 4/6/8-bit storage comparison describe the
  archived width-1.0, 224x224 model. The selected width-0.25, 128x128 model
  does not have a checked-in converted model or ELF.
- The software QAT comparison uses fixed balanced Imagenette subsets, not a
  full validation set and not defect data. The NEU archive could not be
  retrieved here; defect precision/recall results are unavailable.
- The affine W6A8 MAC now implements zero-point-centered operand arithmetic,
  but is not a complete network pipeline. Bias/requantization, nonlinearities,
  layer scheduling, activation movement, and full-network equivalence remain
  open.
- Zynq-7000 and Cyclone V transfer rates are published empirical results from
  different boards and are not EOS S3 timings. Their payload projections are
  not measured whole-model inference.
- KV260 is a sourced board candidate, not a tested deployment. No camera
  capture, board-level W4/W6/W8 inference, or timing/power measurement was
  performed in this session.
- Absolute accelerator latency, energy per inference, model fit after all
  buffers/metadata, FPGA resource utilization, and industrial defect recall
  remain open.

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

## Next Steps

- Download and version the NEU defect dataset; define the operational recall
  gate and perform seeded W8/W6/W4 QAT with held-out lots/lighting when
  available.
- Integrate the complete affine layer pipeline, then place and route on a
  camera-capable FPGA board and compare CPU W8, CPU W6, FPGA W6, and a mapped
  NPU on identical inputs.
- Measure end-to-end latency distributions, line-rate throughput, and
  synchronized rail energy, including camera, memory, and transfer costs.
- Validate KV260 camera compatibility or select a dedicated line-scan capture
  interface; separate off-chip DDR use from on-chip BRAM/URAM residency.
- Revisit the illustrative capacity and quality thresholds before a
  confirmatory study and select a suitable publication venue after the
  measurements are complete.

## References for the current results

- Molanes, R. F., Costas, L., Rodríguez-Andina, J. J., & Fariña, J. (2021).
  Comparative analysis of processor-FPGA communication performance in
  low-cost FPSoCs. *IEEE Transactions on Industrial Informatics, 17*(6),
  3826–3835. [DOI](https://doi.org/10.1109/TII.2020.3015833) ·
  [Zynq-7000 measurements](https://github.com/UviDTE-FPSoC/Zynq7000-time-measurements) ·
  [Cyclone V measurements](https://github.com/UviDTE-FPSoC/CycloneVSoC-time-measurements)
- AMD. *Kria KV260 Vision AI Starter Kit Product Details*, DS986.
  [Official documentation](https://docs.amd.com/r/en-US/ds986-kv260-starter-kit/Product-Details) ·
  [Product page](https://www.amd.com/en/products/system-on-modules/kria/k26/kv260-vision-starter-kit.html) ·
  [camera/video Vitis platforms](https://docs.amd.com/r/en-US/ug1089-kv260-starter-kit/Vitis-Platforms)
- Digilent. *ZedBoard Hardware User Guide*, describing 512 MB DDR3 and LPC FMC.
  [Official board guide](https://digilent.com/reference/_media/zedboard%3Azedboard_ug.pdf#page=4)
- Digilent. *FMC-Pcam Adapter*, compatible with ZedBoard and MIPI CSI-2 camera modules.
  [Adapter details](https://digilent.com/shop/fmc-pcam-adapter/)
- Avnet. *FMC-HDMI-CAM module*, with HDMI input and optional camera-module interface.
  [Product brief](https://www.avnet.com/fsp/opasdata/d120001/medias/docus/53/AES-FMC-HDMI-CAM-G-HDMI-Input-Output-FMC-module-PB.pdf)
- QuickLogic. *EOS S3 Technical Reference Manual*.
  [Official PDF](https://www.quicklogic.com/wp-content/uploads/2024/11/QL-S3-Technical-Reference-Manual.pdf)
- QuickLogic. *EOS S3 Ultra Low Power Multicore MCU Datasheet*.
  [Official PDF](https://www.quicklogic.com/wp-content/uploads/2024/11/QL-EOS-S3-Ultra-Low-Power-multicore-MCU-Datasheet-2020.pdf)
- QuickLogic. *True Wireless Stereo Whitepaper*.
  [Official PDF](https://www.quicklogic.com/wp-content/uploads/2024/11/QL-TWS-Whitepaper-August-14.pdf)
- QuickLogic. *EOS S3 open-source repository*.
  [GitHub](https://github.com/QuickLogic-Corp/EOS-S3)
- QuickLogic. *QuickFeather Lite Development Kit*.
  [Product page](https://www.quicklogic.com/devices/quickfeather-lite-development-kit/)
- Blinkinlabs. *EOS S3 breakout pinout*.
  [Pinout guide](https://blinkinlabs.github.io/QL-EOS-S3-breakout/pinout/)
- Arm. *Cortex-M4 Technical Reference Manual*, DDI 0439B, Table 3-1.
  [Project copy](docs/sources/DDI0439B_cortex_m4_r0p0_trm.pdf)
- AMD. *Versal AI Edge product information*.
  [Product page](https://www.amd.com/en/products/adaptive-socs-and-fpgas/versal/ai-edge-series.html)
- Microchip. *Hailo-8 AI accelerator*.
  [Product page](https://www.microchip.com/en-us/product/hailo-8)
- Nordic Semiconductor. *nRF54LM20B Axon NPU specifications*.
  [Product page](https://www.nordicsemi.com/Products/nRF54LM20B) ·
  [Axon specification](https://docs.nordicsemi.com/r/bundle/ps_nrf54lm20a/page/axons.html?contentId=Pz~24MzWH~Qnh7IkYi65Nw)
- Nordic Semiconductor. *Axon NPU benchmark results*.
  [Official results](https://www.nordicsemi.com/Products/Technologies/Edge-AI/Axon-NPU?lang=en)
- fast.ai. *Imagenette dataset*.
  [Official repository](https://github.com/fastai/imagenette)
- Tang, C., et al. (2022). Mixed-precision neural network quantization via
  learned layer-wise importance. *European Conference on Computer Vision*.
  [Paper](https://arxiv.org/abs/2203.08368)
- Wang, K., et al. (2019). HAQ: Hardware-aware automated quantization with
  mixed precision. *CVPR*.
  [DOI](https://doi.org/10.1109/CVPR.2019.00881)
- Northeastern University. *NEU steel-strip surface-defect dataset*.
  [Dataset information](https://faculty.neu.edu.cn/songkechen/zh_CN/zdylm/263270/list/index.htm)
- Luo, Q., & He, Y. (2016). A cost-effective and automatic surface defect
  inspection system for hot-rolled flat steel. *Robotics and Computer-Integrated
  Manufacturing, 38*, 16–30. [DOI](https://doi.org/10.1016/j.rcim.2015.09.008)
- Song, K., & Yan, Y. (2013). A noise robust method based on completed local
  binary patterns for hot-rolled steel strip surface defects. *Applied Surface
  Science, 285*, 858–864. [DOI](https://doi.org/10.1016/j.apsusc.2013.09.002)
- Garofalo, A., et al. (2020). PULP-NN: Accelerating quantized neural networks
  on parallel ultra-low-power RISC-V processors. *Philosophical Transactions
  of the Royal Society A, 378*(2164), 20190155.
  [DOI](https://doi.org/10.1098/rsta.2019.0155)
- Capotondi, A., et al. (2020). CMix-NN: Mixed low-precision CNN library for
  memory-constrained edge devices. *IEEE Transactions on Circuits and Systems
  II, 67*(5), 871–875. [DOI](https://doi.org/10.1109/TCSII.2020.2983648)
- Nordic Semiconductor. *Axon NPU benchmarks*.
  [Official results](https://www.nordicsemi.com/Products/Technologies/Edge-AI/Axon-NPU?lang=en)
