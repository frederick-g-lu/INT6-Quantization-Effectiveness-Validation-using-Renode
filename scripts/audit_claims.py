#!/usr/bin/env python3
"""Audit README numeric/claim integrity for Phase 9."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBER = re.compile(r"(?<![A-Za-z])[0-9]+(?:\.[0-9]+)?(?![A-Za-z])")


def result_text() -> str:
    return "\n".join(path.read_text(errors="replace") for path in (ROOT / "results").rglob("*") if path.is_file())


def main() -> None:
    readme = (ROOT / "README.md").read_text(errors="replace")
    claims = (ROOT / "docs/CLAIMS.md").read_text(errors="replace")
    results = result_text()
    findings = []
    numeric_tokens = sorted(set(NUMBER.findall(readme)), key=lambda value: (len(value), value))
    missing_numbers = [token for token in numeric_tokens if token not in results]
    if missing_numbers:
        findings.append({"check": "README numbers appear in results", "status": "FAIL", "details": missing_numbers})
    else:
        findings.append({"check": "README numbers appear in results", "status": "PASS"})
    claim_rows = [line for line in claims.splitlines() if line.startswith("|") and "---" not in line and "Claim |" not in line]
    malformed = [line for line in claim_rows if line.count("|") < 5 or "`" not in line]
    findings.append({"check": "claims have label/source/command", "status": "FAIL" if malformed else "PASS", "details": malformed})
    measured_without_hardware = bool(re.search(r"(?i)\bmeasured\b", readme))
    findings.append({"check": "no measured claim without hardware", "status": "FAIL" if measured_without_hardware else "PASS"})
    unexplained = [token for token in ("TODO", "UNKNOWN", "NOT RUN", "PENDING_SOURCE") if token in readme and token not in claims]
    findings.append({"check": "blocked statuses explained", "status": "FAIL" if unexplained else "PASS", "details": unexplained})
    status = "PASS" if all(item["status"] == "PASS" for item in findings) else "FAIL"
    report = {"label": "Analytical", "status": status, "checks": findings, "method": "README text and docs/CLAIMS.md compared with generated files under results/"}
    output = ROOT / "results/audit_claims.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": status, "checks": findings}, indent=2))
    if status != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
