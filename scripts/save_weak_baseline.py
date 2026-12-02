#!/usr/bin/env python3
"""Preserve the pre-correction instruction-count report as superseded evidence."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "results/instr_counts.json"
output = ROOT / "results/instr_counts_weak_baseline.json"
report = json.loads(source.read_text())
report["status"] = "SUPERSEDED"
report["superseded_by"] = "results/instr_counts.json"
report["note"] = "Weak baseline counts came from byte-load kernels; do not use for thresholds."
output.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"output": str(output), "status": report["status"]}, indent=2))
