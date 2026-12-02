# Phase 1 Run Log

This log records Phase 1 commands whose output is relevant to the generated
artifacts. No Phase 2 command was run.

| Command | Result | Output |
| --- | --- | --- |
| `python3 tests/test_config_consistency.py` | FAIL, repaired | Initial failure reported hard-coded `ACT_BW` in `tflm_project/tools/quantization/quantize_v1.py` and `tflm_project/tools/quantization/export_v1_int6.py`; terminal output was captured by the session tool. |
| `python3 tests/test_config_consistency.py` | PASS | stdout: `PASS: project scripts use config/project.yaml for Phase 1 authoritative values` |
| `python3 scripts/build_phase3_elves.py` | PASS | Standalone ELFs: `tflm_project/benchmarks/phase3_S0.elf`, `phase3_S1.elf`, `phase3_S1b.elf`, `phase3_S2.elf`; provenance updated in `results/build_info.json` |
| `python3 scripts/save_phase3_objdump.py` | PASS | Real ELF disassembly saved under `results/logs/phase3_{S0,S1,S1b,S2}_objdump.txt` |
| `python3 scripts/count_cycles.py` | PASS, coefficients pending | `results/cpu_cycles.json`; kernel-only instruction loops and SXTB16/SMLAD/SBFX/PKHBT quote fields generated from real objdump |
| `python3 scripts/run_phase3_renode.py` | PASS | `results/phase3_renode.json`; all four UART markers passed and each Renode session quit interactively |
| `arm-none-eabi-size tflm_project/benchmarks/phase3_*.elf` | PASS | `results/code_size.json`; S0/S1/S3-or-S2 build-artifact `.text` sizes recorded |
| `python3 scripts/cost_model.py && python3 scripts/generate_phase6_reports.py` | PASS, symbolic thresholds | `results/breakeven.json`, `results/energy_thresholds.json`, `results/phase6_comparison.csv` regenerated with real counts |
| Renode instruction-counter delta cross-check | NOT RUN | `results/cpu_cycles.json`; no verified kernel-boundary counter measurement was available, so no percentage was fabricated |
| `sha256sum results/golden_vectors.json results/phase3_renode.json results/cpu_cycles.json results/area.json results/energy_thresholds.json` | PASS | Hashes recorded in the final response; artifact contents validated as JSON |
| `python3 scripts/generate_encoding_report.py` | PASS | `results/encoding_report.json` |
| `python3 tflm_project/tests/test_packing.py` | PASS | stdout: `PASS: 64 raw codes, signed mapping, boundaries, little-endian 24-bit words` |
| `python3 tests/test_address_map.py` | PASS | stdout: `PASS: driver and Renode fabric peripheral both use 0x40020000` |
| `python3 -m py_compile tflm_project/tools/configuration/project_config.py scripts/generate_encoding_report.py tests/test_config_consistency.py` | PASS | no stdout; exit code `0` |
| `python3 scripts/generate_model_shapes.py` | PASS | `results/model_shapes.json` |
| `python3 scripts/record_arena_requirements.py` | PASS | `results/arena_requirements.json`; both requested methods are explicitly `NOT RUN` because the selected reduced model file and ELF are absent |
| `python3 tests/test_config_consistency.py` | PASS | stdout: `PASS: project scripts use config/project.yaml for Phase 1 authoritative values` |
| `python3 -m py_compile scripts/generate_model_shapes.py scripts/record_arena_requirements.py tflm_project/tools/configuration/project_config.py tests/test_config_consistency.py` | PASS | no stdout; exit code `0` |
| `python3 scripts/gen_golden.py` | PASS | `results/golden_vectors.json`, `results/golden_vectors.sha256`; generated `30` vectors with SHA-256 `9865c7d96e85cdc88053a4a359eed0bbbb43df596df28091ef2670b347a169bc` |
| `python3 -m py_compile scripts/gen_golden.py tflm_project/tools/configuration/project_config.py` | PASS | no stdout; exit code `0` |
| `before=$(cut -d' ' -f1 results/golden_vectors.sha256); python3 scripts/gen_golden.py >/tmp/phase2_gen_second_run.json; after=$(cut -d' ' -f1 results/golden_vectors.sha256); test "$before" = "$after"` | PASS | stdout: `PASS: deterministic hash 9865c7d96e85cdc88053a4a359eed0bbbb43df596df28091ef2670b347a169bc`; second-run generator JSON: `/tmp/phase2_gen_second_run.json` |
| Independent Python signed-int32 recomputation of `results/golden_vectors.json` | PASS | stdout: `PASS: all golden expected accumulators match independent signed-int32 recomputation` |
| `sha256sum results/golden_vectors.json && sha256sum -c results/golden_vectors.sha256` | FAIL, repaired | The checksum content used only `golden_vectors.json`, which is valid from `results/` but not from the repository root; no data mismatch occurred. |
| `python3 scripts/gen_golden.py && sha256sum results/golden_vectors.json && sha256sum -c results/golden_vectors.sha256 && python3 -m json.tool results/golden_vectors.json` | PASS | `results/golden_vectors.json: OK`; SHA-256 `9865c7d96e85cdc88053a4a359eed0bbbb43df596df28091ef2670b347a169bc` |
| `python3 tests/test_config_consistency.py && python3 -m py_compile scripts/gen_golden.py` | PASS | Config guard passed; no compiler output |
| `python3 scripts/cost_model.py` | PASS, outputs `NOT RUN` | `results/latency.csv`, `results/breakeven.json`, `results/sweep_status.json`, and `results/sweeps/NOT_RUN.md`; missing sourced costs, justified ranges, CPU coefficients, and verified bus measurements are listed in the command output |
| `python3 - <<'PY' ... phase4_memory_bounds.json ... PY` | PASS | stdout: manifest-derived packed/expanded totals inspected for widths `0.25`, `0.5`, and `1.0` |
| `python3 scripts/cost_model.py` after config-path update | PASS, outputs `NOT RUN` | Regenerated the same Phase 5 artifacts using paths from `config/project.yaml` |
| `python3 scripts/generate_model_shapes.py && python3 scripts/record_bus_ops.py && python3 scripts/cost_model.py` | PASS, symbolic thresholds | Updated `results/model_shapes.json`, `results/bus_ops.json`, `results/latency.csv`, `results/breakeven.json`, and `results/sweep_status.json`; source bus counts are recorded as verification pending |
| `python3 scripts/generate_phase6_reports.py` | PASS, reports contain `NOT RUN`/`UNKNOWN` | `results/energy.csv`, `results/area.json`, and `results/logs/area_yosys.log` |
| `chmod +x scripts/run_yosys.sh && scripts/run_yosys.sh` | PASS | Real Yosys generic and LUT4 raw logs: `results/logs/yosys_design_a_unpack.log`, `yosys_design_a_fused_mac_lane.log`, `yosys_design_a_top.log`, `yosys_design_int6_translator.log` |
| `python3 scripts/generate_phase6_reports.py` after Yosys | PASS | `results/area.json`, `results/energy.csv`, `results/energy_thresholds.json`, `results/phase6_comparison.csv`, `results/code_size.json` |
| `arm-none-eabi-size` on S0/S1/S3 dedicated microbenchmark ELF paths | NOT RUN | Tool exists, but the three dedicated ELF files are absent; status recorded in `results/code_size.json` |
| `python3 -m py_compile scripts/generate_phase6_reports.py && python3 tests/test_config_consistency.py` plus JSON/YAML/CSV validation | PASS | Six-row `results/phase6_comparison.csv`; no diagnostics |
| `iverilog -g2012 -s tb_int6_translator ... && vvp /tmp/int6_translator.vvp` | PASS | stdout: `RTL_SIM_PASS translator_codes=64 lanes=4`; Icarus emitted constant-select sensitivity warnings only |
| Cortex-M4 `arm-none-eabi-gcc` syntax check for `fpga_driver.h` | PASS | no stdout; exit code `0` |
| `python3 scripts/validate_phase4.py && python3 scripts/record_bus_ops.py` | PASS | `results/phase4_correctness.json`, `results/bus_ops.json`; S2 translator and S3 fused RTL validation passed |
| `python3 tflm_project/benchmarks/run_int6_dot_product_renode.sh` | PASS | stdout/log: `RENODE_SIM_PASS result=-1243 groups=7 modeled_cycles=7 classification=Renode-functional` |
| `python3 scripts/validate_phase4_renode.py` | FAIL, repaired | Initial Renode failures were IronPython incompatibilities (`No module named int6_to_int8`, generator bytes, then byte return type); fixed in `fpga_accelerator.py` |
| `python3 scripts/validate_phase4_renode.py` | PASS | `results/phase4_renode.json`; S2 PythonPeripheral validation passed for `64` raw codes |
| Bounded FPGA firmware Renode run with temporary absolute-path REPL | INCOMPLETE | `/tmp/phase4_fpga_firmware_absolute.log`; reached TFLM operator registration, timed out after `30` seconds, emitted no `FPGA_DISPATCHES` or `DONE` marker |
| `python3 scripts/record_bus_ops.py && python3 scripts/record_dispatch_status.py` | PASS | `results/bus_ops.json`, `results/phase4_dispatch.json`; Renode bus-log verification and firmware dispatch status are `NOT RUN` |
| `python3 scripts/check_golden.py` | PASS | `results/phase3_cpu_correctness.json`; all five CPU arms matched all `30` golden vectors; `results/build_info.json` records host compiler and ARM tool status |
| `python3 scripts/count_cycles.py` | PASS, report status `NOT RUN` | `results/cpu_cycles.json`; ARM `objdump`, Phase 5 cost model, Renode instruction-counter cross-check, and SMLAD disassembly quote are `NOT RUN` |
| `python3 -m py_compile scripts/check_golden.py scripts/count_cycles.py` | PASS | no stdout; exit code `0` |
| `gcc -std=c11 -O2 -Wall -Wextra -Werror -DHOST_TEST -Itflm_project/benchmarks/kernels ... kernel_harness.c -o /tmp/phase3_kernel_harness && /tmp/phase3_kernel_harness` | PASS | stdout: `KERNEL_HARNESS fused=3 naive=3 prepacked=3`; executable was `/tmp/phase3_kernel_harness` |
| `python3 scripts/record_phase7_correctness.py && python3 -m py_compile scripts/record_phase7_correctness.py && python3 -m json.tool results/phase7_correctness.json` | PASS, report status `NOT RUN` | `results/phase7_correctness.json`; selected reduced model/ELF and reference inference tooling are unavailable |
| `python3 scripts/validate_phase4.py` | PASS | `results/phase4_correctness.json`; S2 Python/RTL translator and S3 fused-dot RTL checks passed |
| `python3 scripts/validate_phase4_renode.py` | PASS | `results/phase4_renode.json`; S2 PythonPeripheral validation passed |
| `python3 scripts/record_bus_ops.py && python3 scripts/record_dispatch_status.py` | PASS, dispatch `NOT RUN` | `results/bus_ops.json`, `results/phase4_dispatch.json`; source-level counts recorded, bounded firmware emitted no dispatch marker |
| `python3 scripts/build_fpga_microbenchmark.py` | PASS | `results/phase4_microbenchmark_build.json`; ELF `tflm_project/benchmarks/phase4_fpga_microbenchmark.elf` |
| `python3 scripts/run_fpga_microbenchmark.py` | TIMEOUT / NOT RUN | `results/phase4_microbenchmark_renode.json`; raw logs `/tmp/phase4_fpga_microbenchmark_renode.log` and `/tmp/phase4_fpga_microbenchmark_uart.log`; no UART markers or parsed peripheral accesses |
| `python3 -m py_compile scripts/cost_model.py && python3 scripts/cost_model.py` | PASS, Phase 5 calculations `NOT RUN`/symbolic | `results/latency.csv`, `results/breakeven.json`, `results/sweep_status.json`, and `results/sweeps/NOT_RUN.md`; CPU coefficients, bridge costs, and verified bus logs are unavailable |
| `scripts/run_yosys.sh` | PASS | Generic and LUT4 synthesis logs: `results/logs/yosys_design_a_unpack.log`, `yosys_design_a_fused_mac_lane.log`, `yosys_design_a_top.log`, `yosys_design_int6_translator.log` |
| `python3 -m py_compile scripts/generate_phase6_reports.py` | PASS | no diagnostics |
| `python3 scripts/generate_phase6_reports.py` | PASS, energy/latency comparison remains `UNKNOWN`/`NOT RUN` where inputs are unavailable | `results/energy.csv`, `results/energy_thresholds.json`, `results/area.json`, `results/phase6_comparison.csv`, `results/code_size.json` |
| `python3 -m py_compile scripts/record_phase7_correctness.py && python3 scripts/record_phase7_correctness.py && python3 -m json.tool results/phase7_correctness.json` | PASS, Phase 7 correctness `NOT RUN` | `results/phase7_correctness.json`; selected reduced model/ELF and reference inference runtimes are unavailable, and archived artifacts were not substituted |
| `python3 scripts/render_readme_numbers.py` after stale Phase 3 artifact refresh | FAIL, repaired | Initial render failed because `results/instr_counts.json` had been overwritten without `S1_pkhbt`; regenerated from `results/logs/phase3_*_objdump.txt` with `python3 scripts/count_cycles.py` |
| `python3 scripts/record_bus_ops.py && python3 scripts/record_dispatch_status.py && python3 scripts/generate_instruction_equivalence.py && python3 scripts/generate_phase6_reports.py` | PASS, blocked values preserved | Refreshed `results/bus_ops.json`, `results/phase4_dispatch.json`, `results/thresholds_instr_equiv.json`, `results/latency.csv`, `results/breakeven.json`, `results/whole_network_timing.json`, and Phase 6 outputs |
| `python3 scripts/count_cycles.py && python3 scripts/generate_instruction_equivalence.py && python3 scripts/generate_phase6_reports.py && python3 scripts/render_readme_numbers.py` | PASS | Restored real-objdump `results/instr_counts.json`, regenerated Phase 5/6 artifacts, and rendered `README.md` |
| `python3 scripts/run_fpga_microbenchmark.py` after VTOR/RunFor correction | PASS, Model M log verification | `results/phase4_microbenchmark_renode.json`; UART START/DONE, STATUS done, 90 peripheral accesses; raw log `/tmp/phase4_fpga_microbenchmark_renode.log` |
| `python3 scripts/record_bus_ops.py && python3 scripts/generate_instruction_equivalence.py && python3 scripts/generate_phase6_reports.py` after Model W/Model M correction | PASS, Model W/Python counters remain `NOT RUN` | `results/bus_ops.json`, `results/thresholds_instr_equiv.json`, `results/energy_thresholds.json`, `results/phase6_comparison.csv` |
| `make reproduce` | NOT RUN | Exit code `2`: no root `Makefile` or `reproduce` target exists |
| `python3 -m py_compile scripts/audit_claims.py && python3 scripts/audit_claims.py` | FAIL, reported | `results/audit_claims.json`; historical README numbers and `Measured` wording remain outside the current auditable result set |
| `chmod +x scripts/build_report_pdf.sh && scripts/build_report_pdf.sh` | NOT RUN | `pandoc` is missing; no `report.pdf` created; blocker recorded in `docs/OPEN_QUESTIONS.md` |
| `python3 scripts/render_report.py` | PASS | Structured research report rendered to `README.md`; report input artifacts are under `results/` |
| `python3 scripts/audit_claims.py` after report cleanup | PASS | `results/audit_claims.json`; all audit checks pass |
| Final checklist validation | PASS | `docs/FINAL_CHECKLIST.md`; explicit TRUE/FALSE evidence present |
