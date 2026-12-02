# Open Questions

## Model configuration

The selected end-to-end configuration is width multiplier `0.25` and input
size `128x128` (**Human-provided** decision). The cost-model shape report
contains manifest-derived shapes for widths `0.25`, `0.5`, and `1.0` at this
input size: [model_shapes.json](../results/model_shapes.json).

The full MobileNetV1 width `1.0` at input `224x224` failed tensor allocation in
the existing Renode record: requested `1663488` bytes, with `420036` bytes
available. These values are **Modeled** evidence from
[sub8_cpu_fpga_comparison.md](../tflm_project/results_v1/sub8_cpu_fpga_comparison.md).

Arena requirements for the selected reduced configuration are recorded by both
requested methods in [arena_requirements.json](../results/arena_requirements.json):

| Candidate | Width multiplier | Input size | Required arena |
| --- | --- | --- | --- |
| Selected reduced model | `0.25` | `128x128` | `NOT RUN` for analytical and Renode methods |

The analytical method is `NOT RUN` because no selected reduced model file is
checked in and no local TFLite parser/model converter is available. The Renode
method is `NOT RUN` because no firmware ELF for the selected configuration
exists; the existing Renode scripts point to different archived artifacts.

## Hardware source

Add the exact EOS S3 datasheet or SDK-header citation for base address
`0x40020000`. Also source the fabric-bridge read latency, write latency, CPU
clock domain, and fabric clock domain. These values are required before the
cost model can treat them as sourced parameters.

## Weight-memory fit

The archived width-1.0 manifest contains 4,209,088 weights. Ideal packed
payload sizes are 4,209,088 bytes at W8, 3,156,816 at W6, and 2,104,544 at W4;
these exclude model metadata, firmware, and runtime buffers. Even W4 is just
over the nominal 2 MiB flash capacity used by the analytical report. This is
not a fit result for the selected width-0.25, 128x128 model: that converted
model and its firmware ELF are not checked in. Model fit for the selected
configuration remains open.

## Cost-model sources

The ARM Table 3-1 transcription now sources one-cycle move/ALU/MUL/MLA rows and
`2b` load/store rows under the zero-wait-state condition. Branch timing and
the exact SBFX/SXTB16 timing needed by the disassembled loops are still
`PENDING_SOURCE`; mixed `other` instructions cannot be assigned a cycle count
without their exact rows.

The EOS S3 TRM now sources C40/WB_CLK at a maximum of 10 MHz (Table 11-1,
printed pp. 90–91; Chapter 36, §36.3, printed p. 341), so its period at that
limit is 100 ns.
This is a clock period, not an observed or guaranteed completed bridge access
time. The TRM does not give read/write latency, ACK cycles, polling interval,
or call setup; configured CPU and fabric clocks also remain to be measured.
The TRM conflicts on C41: Table 11-1 says 20 MHz, while §§36.2–36.3 say 10 MHz.
Use 10 MHz as the conservative PKFB operating limit pending clarification. This
does not change the C40 Wishbone entry.

Does the EOS S3 fabric have any bus-master or DMA path to M4 SRAM? The human
must supply the exact TRM section before Model M can be treated as a sourced
data-movement path.

Therefore cycle-based latency, thresholds, access-bound frequencies, and
break-even lengths remain `PENDING_SOURCE`, not numeric results.

## Energy and area sources

The EOS S3 datasheet excerpt now sources CoreMark current/power inputs and the
derived CPU cycle energies at 1.0 V and 1.1 V. The Cortex-M4 TRM instruction
cycle table is still required before CPU-arm energy can be computed. Fabric
dynamic energy per cycle, bus-transfer energy, flash-read energy, and CPU stall
power fraction `phi` remain `NEEDS_HUMAN_SOURCE`; absolute FPGA-arm energy is
therefore `UNKNOWN` and only the `e_fabric/e_cycle` and `phi` ratio form is
reported.

Completed Wishbone access time remains `PENDING_SOURCE`; do not treat 100 ns
as a measured access time. The firmware/Renode `f_cpu` must be reported with
every access-bound result.

Hardware values that still need primary-source verification are listed in
[UNVERIFIED_PARAMETERS.md](UNVERIFIED_PARAMETERS.md). A source is sufficient
only when its cited section supports the exact value and use described.

Yosys `synth_quicklogic` is available, but its help lists only `pp3` and
`qlf_k6n10f`; no EOS S3 family is confirmed. `vpr`, QORC, F4PGA, and confirmed
QuickLogic architecture files were not found. EOS S3 place-and-route remains
`NOT RUN`.

Phase 9 PDF rendering is `NOT RUN`: `pandoc` is not installed. A PDF engine
was not probed after the missing pandoc prerequisite; install pandoc and a
confirmed PDF engine before rerunning `scripts/build_report_pdf.sh`.
