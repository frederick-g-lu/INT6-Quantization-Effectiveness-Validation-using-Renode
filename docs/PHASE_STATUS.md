# Phase Status

Updated: 2026-10-01

## Phase 5

| Item | Status | Evidence | Blocking input |
| --- | --- | --- | --- |
| ARM instruction rows | PARTIAL_SOURCED | `results/instr_counts.json`; ARM Table 3-1 transcription | Branch and exact SBFX/SXTB16 timing rows were not supplied |
| Zero-wait-state condition | SOURCED | `config/cost_model.yaml`; ARM Table 3-1, §3.3.1, printed page 3-4 | None for the stated assumption |
| Wishbone clock | SOURCED_PARTIAL | EOS S3 TRM, Chapter 36 §36.3 p. 341; `docs/sources/eos-s3-bridge-wishbone.txt` | C40 limit sourced; exact configured clock and bridge access latency unknown |
| Minimum Wishbone access time | Analytical lower-bound scenario | `results/thresholds_instr_equiv.json` | 100 ns is one C40 period, not measured access latency |
| Instruction counts | Analytical | `results/instr_counts.json` from `results/cpu_cycles.json` | None for counts; cycle conversion remains incomplete |
| Access bound | PENDING_SOURCE | `results/thresholds_instr_equiv.json`; `results/access_bound.json` | CPU cycles per group and complete quoted instruction classes |
| Latency and cycle thresholds | PENDING_SOURCE | `results/latency.csv`; `results/breakeven.json` | CPU cycles, bridge read/write/setup/poll costs, S3 CPU disassembly |
| Break-even length | PENDING_SOURCE | `results/breakeven.json` | Same as latency |
| Whole-network widths 0.25, 0.5, 1.0 at input 128 | PENDING_SOURCE | `results/whole_network_timing.json` | Activation spatial MAC totals absent from the manifest |

## Phase 6

CPU-arm energy remains `PENDING_SOURCE` until the sourced instruction-cycle
mapping is complete. S2/S3 energy remains `UNKNOWN`, with ratio forms in
`e_fabric/e_cycle` and `phi`, because those event energies are not sourced.

## Scope

`README.md` was not edited. Phase 9 was not started.
