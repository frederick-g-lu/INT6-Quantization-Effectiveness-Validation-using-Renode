# Final Checklist

Phase 9 self-review based on the Research Integrity Statement in the original
README. Evidence is recorded without upgrading blocked work to a pass.

| Condition | Status | Evidence |
| --- | --- | --- |
| Complete weights are exported rather than only sampled weights. | TRUE | `results/golden_vectors.json`; Phase 2 validation |
| Hardware representation is exactly decodable. | TRUE | `docs/INT6_FORMAT.md`; Phase 2 validation |
| Software and RTL agree on signed interpretation. | TRUE | `results/phase4_correctness.json`; `results/phase4_renode.json` |
| RTL has been simulated. | TRUE | `results/phase4_correctness.json` |
| Synthesis results exist. | TRUE | `results/area.json`; `results/logs/yosys_*.log` |
| Renode assumptions are documented. | TRUE | `docs/OPEN_QUESTIONS.md`; `results/run_log.md` |
| Current performance claims rely only on hard-coded speedup constants. | FALSE | `README.md` Phase 8 report; `results/latency.csv` |
| INT6 and INT8 experimental configurations are consistent. | TRUE | `config/project.yaml`; `results/phase2_validation.json` |
| Physical hardware measurement exists. | FALSE | `results/phase7_correctness.json`; `config/energy_model.yaml` |
| Whole-network modeled latency is established. | FALSE | `results/whole_network_timing.json`; `results/latency.csv` |
| Absolute energy comparison is established. | FALSE | `results/energy.csv`; `results/energy_thresholds.json` |
| EOS S3 place-and-route is established. | FALSE | `results/area.json` |
| Fresh-clone reproduction target is available. | FALSE | `make reproduce` failed: no root target |
| Research report PDF was rendered. | FALSE | `scripts/build_report_pdf.sh` returned `NOT RUN: pandoc is missing` |
| Claims audit passes. | FALSE | `results/audit_claims.json` |
| Human sign-off questions are resolved or listed as limitations. | TRUE | `docs/OPEN_QUESTIONS.md`; `docs/UNVERIFIED_PARAMETERS.md` |
