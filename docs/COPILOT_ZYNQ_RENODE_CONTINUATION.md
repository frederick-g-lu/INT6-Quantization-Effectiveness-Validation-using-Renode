# Continuation: Zynq Renode CPU INT8 vs FPGA INT6 benchmark

## User goal

Instrument the ZedBoard/Zynq-7000 Renode model to compare matched CPU INT8 inference with CPU plus FPGA INT6, obtain simulator instruction/time results, combine them carefully with published Zynq transfer throughput, and update README with a defensible feasibility conclusion. Do not label Renode model output as physical-board measurements.

## Findings so far

- The existing `scripts/validate_zynq_renode.py` drives the modeled peripheral from Renode monitor bus commands. Its saved artifact `results/zynq_renode.json` has 64 translation codes and six dot-product vectors passing, but does not execute CPU inference or model GP1 timing.
- Zynq-7000 Renode platform has an ARMv7-A Cortex-A9 CPU and a 667 MHz private timer in `/opt/renode/platforms/cpus/zynq-7000.repl`.
- Published 2 MiB transfer data in `results/cross_board_transfer_measurements.json`: ZedBoard GP1 CPU->FPGA 33.193697 MB/s; FPGA->CPU 40.213786 MB/s. These are empirical physical-board throughput data, not Renode timing.
- `arm-none-eabi-gcc` is installed. A temporary Cortex-A9 benchmark source and linker/startup were created at `/tmp/zynq_bench.c`, `/tmp/zynq_start.S`, `/tmp/zynq.ld`; ELFs at `/tmp/zynq_cpu8.elf` and `/tmp/zynq_fpga6.elf`. They are not yet validated, not checked in, and the draft FPGA code needs review (weight/activation addressing, affine vs signed semantics, memory layout).
- Tried `renode --config /tmp/... --console --disable-xwt -P -1 ...`; it first got past the config lock but failed writing `/home/xgyu/.config/renode/history` because that path was read-only. The user authorized fixing the Renode config issue. `mkdir/touch /home/xgyu/.config/renode/history` via escalated execution was approved, but subsequent runs still failed: `File ...config.lock not locked.` Renode `--config` did not reliably resolve this. Investigate the Renode lock file behavior. Avoid changing/removing arbitrary user config files without inspecting and confirming ownership.
- A fresh Renode invocation with default config now still fails at `~/.config/renode/config.lock not locked`.

## Next concrete work

1. Inspect `/home/xgyu/.config/renode` entries and lock file state (read-only first). Determine whether stale `.lock` files exist and whether Renode's PosixFileLocker expects a lock file created/opened with a specific API. Try a fresh task-specific config path under `/tmp` with the exact config format; check Renode docs/source for `--config` behavior.
2. Once Renode starts, create a persistent script under `scripts/` that builds two identical Cortex-A9 bare-metal workloads and runs them on ZedBoard: (a) CPU INT8 dot products; (b) CPU MMIO setup/transfers + PythonPeripheral INT6 dot product. Use identical weights/activations and assert equal outputs. Capture `sysbus.cpu ExecutedInstructions` deltas at before/after sentinels. Capture global/private timer ticks if valid and convert only using the timer's documented frequency; determine whether Renode advances those timers during CPU execution.
3. Add a modelled service delay only if explicitly parameterized and derived from published transfer rate. Distinguish observed simulator instruction counts, simulator virtual time, transfer projection from physical measured bandwidth, and real hardware measurements.
4. Run multiple shapes (e.g., K=9, 27, 512, 1024) and repeated runs, exclude firmware setup/warmup consistently or report it separately. Confirm no result is optimized away; verify numerical equality.
5. Update `README.md` with a table showing CPU INT8 and CPU+FPGA INT6 instruction counts / virtual times, transfer terms, and conclusions. If Renode's Cortex-A9 model is not cycle-accurate or the peripheral has no timing, say no physical inference latency conclusion is possible. Do not state INT6 faster unless matched modeled time including bridge is lower.
6. Run `python3 scripts/audit_claims.py` and `git diff --check`; update claim ledger and audit script to describe methods/limits.

## Key technical caution

Renode instruction count is simulator execution evidence, not hardware cycles. PythonPeripheral calculations are instantaneous in virtual time unless a delay is modeled. Published GP1 throughput can support a transfer-time projection (`bytes / 33.193697 MB/s`), but it cannot be called an actual Renode or inference measurement. Use “simulated instructions,” “virtual time,” and “published-rate projection” labels precisely.
