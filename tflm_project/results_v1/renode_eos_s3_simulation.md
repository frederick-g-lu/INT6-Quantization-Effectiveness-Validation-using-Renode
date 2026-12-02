# EOS S3 / QuickFeather Renode run record

**Run date:** 2026-09-28  
**Renode:** 1.17.0 (`1.17.0+20260907gitf1dd1b4af`)  
**Result:** The base QuickFeather platform description was loaded, but the MobileNet firmware did not run because the expected ELF is absent. The FPGA-overlay configuration also did not finish loading because Renode could not resolve the relative Python peripheral filename. No inference or accelerator operation is claimed as completed in Renode.

## Purpose

This run checks whether the repository's existing Renode configurations can instantiate the EOS S3 QuickFeather platform and launch the INT8/INT6 firmware. Renode is a virtual platform; even a successful software inference run would not measure an actual eFPGA implementation unless the RTL/FPGA timing model were explicitly connected and validated.

## Configuration checked

- `mobilenet_inference/mobilenet.resc`: base EOS S3 QuickFeather platform plus external QSPI/SRAM and INT8 ELF.
- `mobilenet_inference/mobilenet_fpga.resc`: custom EOS S3 REPL with an FPGA accelerator peripheral plus INT6 simulation ELF.
- `mobilenet_inference/eos-s3-fpga.repl`: overlays QSPI, extended SRAM, and the Python peripheral at `0x40020000`.

The REPL file used `#` comment markers, which Renode rejected as syntax. Those comment lines have been converted to `//`; this is only a syntax correction and does not change the board model.

## Runs and observations

The base platform command was run from `tflm_project/mobilenet_inference` so its relative resources resolve as written:

```sh
renode --config /tmp/int6renode.conf --console --disable-xwt -P -1 \
  mobilenet.resc -e 'pause; quit'
```

Renode reported `System bus created`, then failed at `sysbus LoadELF` because `../mobilenet_v1_int8_eos_s3_renode.elf` is not present. In Renode 1.17.0 this missing-file condition is reported as a `LoadELF` parameter-signature mismatch. The corresponding INT6 and FPGA-enabled ELF files are also absent. A repository check found no `.elf` files in `tflm_project`; the configured `arm-none-eabi-g++` tool is not installed in this environment. Therefore the processor did not execute MobileNet firmware and no UART inference output was produced.

The FPGA overlay was also attempted from that directory. After the comment syntax correction, Renode reported that it could not find the source file `../fpga_accelerator.py` for the Python peripheral. The relative `filename` is not resolved from the REPL's location by the Renode Python peripheral loader in this installed setup. A temporary REPL using an absolute filename constructed the overlay successfully and reached the same missing-ELF `LoadELF` failure; no Python API or register error occurred. The absolute path is environment-specific and unsuitable as a committed portable path, so the checked-in overlay remains unverified as a portable configuration.

For diagnosis, a temporary absolute path to the local Python file was used once. With the UTF-8 coding declaration present, Renode instantiated the FPGA-overlay REPL and advanced to the same missing-ELF step. That confirms that Renode can parse the board overlay and load the Python source by absolute path; it does not verify register behavior, since firmware never ran and no accelerator MMIO transaction was successfully tested. The checked-in REPL retains its relative path so it does not embed this machine's home directory.

## Evidence classification

| Observation | Classification | What it establishes |
|---|---|---|
| Renode starts; base board description creates a system bus | Renode platform-model setup | The board model can be instantiated up to the firmware-loading step |
| Temporary absolute Python path lets FPGA overlay instantiate | Renode platform-model setup | The REPL and Python source can be constructed in this environment; no operation was exercised |
| ELF load fails for missing file | Renode setup failure | No firmware behavior, inference, or accelerator driver execution was tested |
| FPGA REPL cannot resolve its Python peripheral path | Renode integration failure | The current project overlay is not yet reproducibly loadable as configured |
| FPGA cycle counts in `fpga_accelerator.py` | Analytical model values | They are not measured CPU cycles, FPGA cycles, or hardware speedup |
| RTL dot-product run in `int6_dot_product_experiment.md` | RTL-simulated | Independent of this failed Renode firmware run; not board performance |

## Limits of Renode compared with a physical board

Renode can help test firmware boot, register access, control flow, memory-map assumptions, and software-visible output when the corresponding models and firmware are present. It cannot establish the following hardware results for this project:

- EOS S3 eFPGA place-and-route success, fabric resource use, maximum clock, or timing closure.
- Physical INT6 MAC latency, throughput, power, energy, or thermal behavior.
- Real SRAM/flash wait states, contention, DMA behavior, or board-level data-transfer cost unless modeled and calibrated.
- That the mapped aperture or software register protocol matches the programmed silicon merely because a Renode REPL accepts it.
- Correctness of an RTL accelerator from a Python peripheral that emulates register behavior. The Python model is functional software and does not execute the Verilog.
- End-to-end acceleration or a speedup claim. That requires matched MCU and FPGA workloads, identical data, actual transfer/setup timing, and board measurements.

Even after the firmware ELF is built and the virtual inference succeeds, results must be labeled **Renode-simulated**. Hardware claims need synthesis reports and, for runtime and power claims, tests on an actual EOS S3 board.

## Steps required to resume

1. Build both firmware variants with the repository's ARM toolchain and verify the expected ELF paths.
2. Make the REPL's Python peripheral path portable and compatible with Renode's PythonPeripheral execution model; then verify register reads/writes against known vectors.
3. Run the base INT8 and INT6 firmware in Renode and save the complete UART logs, exit state, input/model hashes, and Renode version.
4. Treat Renode cycles as simulator output only. Separately synthesize the Verilog for EOS S3 and then test the programmed design on a physical board before reporting FPGA performance.
