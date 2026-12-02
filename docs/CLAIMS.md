# README Claim Ledger

This ledger covers the current Phase 8 sections in `README.md`. Historical
material below the Phase 8 report is retained as legacy context and is not a
current result claim.

| Claim | Label | Source file | Command to reproduce |
| --- | --- | --- | --- |
| The latency artifact is `NOT RUN` because required CPU and bridge cost inputs are unavailable. | Analytical | results/latency.csv | `python3 scripts/cost_model.py` |
| The Phase 8 decision outcome is `NOT RUN`; no whole-network rule outcome is selected. | Analytical | results/breakeven.json; results/sweep_status.json | `python3 scripts/cost_model.py` |
| Absolute energy is `UNKNOWN`. | Analytical | results/energy.csv; results/energy_thresholds.json | `python3 scripts/generate_phase6_reports.py` |
| Generic Yosys area is synthesized and EOS S3 place-and-route is `NOT RUN`. | Synthesized | results/area.json; results/logs/ | `scripts/run_yosys.sh && python3 scripts/generate_phase6_reports.py` |
| Whole-model end-to-end correctness is `NOT RUN`. | Modeled | results/phase7_correctness.json | `python3 scripts/record_phase7_correctness.py` |
| The listed prior-art areas are `UNVERIFIED` and excluded from novelty claims. | Assumption | README.md | Manual verification required; no repository command claims verification |
| Renode functional validation is not cycle-accurate hardware timing. | Modeled | results/phase3_renode.json; results/phase4_renode.json | `python3 scripts/run_phase3_renode.py && python3 scripts/validate_phase4_renode.py` |
| The datasheet sources CoreMark current values of 75 and 84 uA/MHz at the stated 1.0 V and 1.1 V conditions, and 77 and 86 uA/MHz at 40 MHz. | Measured | config/cost_model.yaml; docs/sources/eos_s3_datasheet_v3.3d_p108-109.txt, Table 49, page 109 | `python3 scripts/generate_phase6_reports.py` |
| The datasheet sources M4F power of 75 uW/MHz at 1.0 V and an AVDD 1.8 V CoreMark/HSOSC 20 MHz term of 31 uW. | Measured | config/cost_model.yaml; docs/sources/eos_s3_datasheet_v3.3d_p108-109.txt, Tables 47 and 50, pages 108-109 | `python3 scripts/generate_phase6_reports.py` |
| The derived CPU cycle energies are 75 pJ/cycle at 1.0 V and 92.4 pJ/cycle at 1.1 V. | Analytical | config/cost_model.yaml | `python3 scripts/generate_phase6_reports.py` |
| CPU-arm energy remains `PENDING_SOURCE` until the Cortex-M4 TRM instruction-cycle table is available. | Analytical | results/energy.csv; docs/UNVERIFIED_PARAMETERS.md | `python3 scripts/generate_phase6_reports.py` |
| S2 and S3 energy is `UNKNOWN`; ratio thresholds remain in e_fabric/e_cycle and phi. | Analytical | results/energy.csv; results/energy_thresholds.json; config/energy_model.yaml | `python3 scripts/generate_phase6_reports.py` |
| S2 and S3 driver active access counts are exact source-level counts: S2 has 7 and S3 has 8 accesses per call. | Analytical | results/energy.csv; results/bus_ops.json; tflm_project/include/fpga_driver.h | `python3 scripts/record_bus_ops.py && python3 scripts/generate_phase6_reports.py` |
| The access-bound result is `PENDING_SOURCE` without a sourced minimum access time and sourced CPU cycles per group. | Analytical | results/access_bound.json; scripts/access_bound.py | `python3 scripts/access_bound.py --arm S3` |
| EOS S3 place-and-route is `NOT RUN` because no VPR, QORC/F4PGA installation, or confirmed EOS S3 QuickLogic architecture was found. | Synthesized | results/build_info.json; results/logs/toolchain_probe_summary.txt | `yosys -h synth_quicklogic; which vpr; find ...` |
| ARM Table 3-1 sources one-cycle move/ALU/MUL/MLA rows and `2b` load/store rows under a zero-wait-state condition. | Analytical | config/cost_model.yaml; docs/sources/DDI0439B_cortex_m4_r0p0_trm.pdf | `python3 scripts/generate_instruction_equivalence.py` |
| The C40/WB_CLK maximum is 10 MHz; its clock period at that limit is 100 ns. This is not measured bridge access latency. | Analytical from sourced clock limit | config/cost_model.yaml; docs/sources/eos-s3-bridge-wishbone.txt; QuickLogic EOS S3 TRM, Ch. 36 §36.3 p. 341 | `python3 scripts/generate_instruction_equivalence.py` |
| Exact disassembly instruction counts are recorded for S0, S1, S1b, and S2 software parts. | Analytical | results/instr_counts.json; results/cpu_cycles.json | `python3 scripts/generate_instruction_equivalence.py` |
| CPU cycles per group, access-bound frequencies, latency, cycle thresholds, and break-even lengths are `PENDING_SOURCE`. | Analytical | results/thresholds_instr_equiv.json; results/latency.csv; results/breakeven.json | `python3 scripts/generate_instruction_equivalence.py` |
| Whole-network timing and energy for widths 0.25, 0.5, and 1.0 at input size 128 are `PENDING_SOURCE`. | Analytical | results/whole_network_timing.json | `python3 scripts/generate_instruction_equivalence.py` |
| The Phase 8 latency table contains generated Analytical rows for every reported arm and workload; unavailable latency and time fields remain `NOT RUN`. | Analytical | results/latency.csv | `python3 scripts/cost_model.py` |
| The Phase 8 energy table preserves `PENDING_SOURCE` for CPU-arm totals and `UNKNOWN` for FPGA-arm absolute energy. | Analytical | results/energy.csv; results/energy_thresholds.json | `python3 scripts/generate_phase6_reports.py` |
| The Phase 8 area table reports generic-Yosys synthesis only and preserves EOS S3 place-and-route as `NOT RUN`. | Synthesized | results/area.json | `scripts/run_yosys.sh && python3 scripts/generate_phase6_reports.py` |
| The selected whole-model Phase 7 correctness result is `NOT RUN` with hashes `UNKNOWN`. | Modeled | results/phase7_correctness.json | `python3 scripts/record_phase7_correctness.py` |
| The overall Phase 8 outcome is `Not determined` because latency, thresholds, directions, sweeps, and whole-network totals are unavailable or pending source. | Analytical | results/latency.csv; results/thresholds_instr_equiv.json; results/sweep_status.json; results/whole_network_timing.json | `python3 scripts/render_readme_numbers.py` |
| The golden set contains 30 passing vectors and all required coverage cases. | Analytical | results/phase3_vector_coverage.json; results/phase3_cpu_correctness.json; results/phase3_renode.json | `python3 scripts/report_phase3_vector_coverage.py && python3 scripts/check_golden.py && python3 scripts/run_phase3_renode.py` |
| Exact instruction counts are recorded for S0, S1, S1_pkhbt, S1b, and unpack. | Analytical | results/instr_counts.json | `python3 scripts/count_cycles.py` |
| Source-level S2 and S3 bus operations are recorded, while three-way verification is `NOT RUN`. | Analytical | results/bus_ops.json; results/phase4_microbenchmark_renode.json | `python3 scripts/record_bus_ops.py` |
| Instruction-equivalent reports contain Model W sensitivity tables, dynamic S2/S3 executed-instruction counts per workload as `PENDING_SOURCE`, and every workload verdict is `PENDING_SOURCE` with direction `UNKNOWN`. | Analytical | results/thresholds_instr_equiv.json; results/phase3_fpga_microbenchmark_instruction_counts.json | `python3 scripts/generate_instruction_equivalence.py` |
| The per-workload findings for stem, depthwise, pointwise_small, pointwise_medium, pointwise_large, and fc are not established because no numeric threshold supports a verdict or direction. | Analytical | results/thresholds_instr_equiv.json | `python3 scripts/generate_instruction_equivalence.py` |
| The sourced M4 cycle-energy derivations are 75 pJ/cycle at 1.0 V and 92.4 pJ/cycle at 1.1 V, with typical reference-board CoreMark conditions rather than this project's kernels. | Analytical | config/cost_model.yaml; docs/sources/eos_s3_datasheet_v3.3d_p108-109.txt | `python3 scripts/generate_phase6_reports.py` |
| Generic Yosys area is synthesized and EOS S3 place-and-route is `NOT RUN`. | Synthesized | results/area.json; results/logs/ | `scripts/run_yosys.sh && python3 scripts/generate_phase6_reports.py` |
| Whole-network latency, energy, hardware speedup, EOS S3 utilization, and reduced-model end-to-end correctness are not established. | Analytical | results/latency.csv; results/energy.csv; results/area.json; results/phase7_correctness.json | `python3 scripts/render_readme_numbers.py` |
| The ARM cycle rows remain to be verified against the full cited instruction table; the C40 clock limit is verified in the EOS S3 TRM, while completed bridge latency remains unknown. | Assumption / sourced partial | config/cost_model.yaml; docs/sources/arm-cortex-m4-trm-timing.txt; docs/sources/eos-s3-bridge-wishbone.txt | `python3 scripts/generate_instruction_equivalence.py` |
| CPU cycle conversion, bridge costs, event-energy parameters, complete activation totals, and whole-network timing remain unavailable or `PENDING_SOURCE`. | Analytical | config/cost_model.yaml; config/energy_model.yaml; results/whole_network_timing.json | `python3 scripts/render_readme_numbers.py` |
| No physical-board measurement exists for this project. | Analytical | results/phase7_correctness.json; results/energy_model.yaml | `python3 scripts/record_phase7_correctness.py && python3 scripts/generate_phase6_reports.py` |
| Renode results are functional validation and not Cortex-M4 cycle-accurate timing. | Modeled | results/phase3_renode.json; results/phase4_renode.json | `python3 scripts/run_phase3_renode.py && python3 scripts/validate_phase4_renode.py` |

No Phase 8 claim uses a numeric speedup, break-even value, whole-network
latency, energy value, or physical hardware measurement because those values
are not present as valid generated results.
