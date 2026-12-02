#!/usr/bin/env python3
"""Validate the Phase 2 contract and deterministic golden-vector artifact."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_WORKLOADS = {"stem", "depthwise", "pointwise_small", "pointwise_medium", "pointwise_large", "fc"}
REQUIRED_PATTERNS = {"all_min", "all_max", "alternating", "random", "model_weights_random_activations"}


def signed_int6(raw: int) -> int:
    return raw - 64 if raw & 0x20 else raw


def recompute(vector: dict) -> int:
    accumulator = 0
    for raw_weight, activation in zip(vector["weights_raw_int6"], vector["activations_int8"]):
        accumulator = (accumulator + signed_int6(raw_weight) * activation) & 0xFFFFFFFF
    return accumulator - 0x100000000 if accumulator & 0x80000000 else accumulator


def main() -> None:
    contract_path = ROOT / "docs/KERNEL_CONTRACT.md"
    golden_path = ROOT / "results/golden_vectors.json"
    hash_path = ROOT / "results/golden_vectors.sha256"
    contract = contract_path.read_text()
    golden = json.loads(golden_path.read_text())
    vectors = golden["vectors"]
    failures = []
    required_contract_terms = ("acc = sum(w[i] * x[i])", "signed INT6", "signed INT8", "32-bit", "zero-point", "Bias", "requantization", "ReLU6")
    for term in required_contract_terms:
        if term not in contract and term.lower() not in contract.lower():
            failures.append(f"missing contract term: {term}")
    workloads = {vector["workload"] for vector in vectors}
    patterns = {vector["pattern"] for vector in vectors}
    if not REQUIRED_WORKLOADS.issubset(workloads):
        failures.append("missing workload coverage")
    if not REQUIRED_PATTERNS.issubset(patterns):
        failures.append("missing pattern coverage")
    for index, vector in enumerate(vectors):
        if recompute(vector) != vector["expected_acc_int32"]:
            failures.append(f"expected accumulator mismatch at vector {index}")
        if vector["packed_code_count"] < vector["K"] or vector["padding_codes"] != vector["packed_code_count"] - vector["K"]:
            failures.append(f"padding metadata mismatch at vector {index}")
        if not vector["padding_included_in_packed_test"]:
            failures.append(f"padding test flag missing at vector {index}")
    digest = hashlib.sha256(golden_path.read_bytes()).hexdigest()
    recorded = hash_path.read_text().split()[0]
    if digest != recorded:
        failures.append("golden hash mismatch")
    report = {
        "label": "Analytical",
        "status": "PASS" if not failures else "FAIL",
        "source": str(golden_path.relative_to(ROOT)),
        "contract": str(contract_path.relative_to(ROOT)),
        "hash_file": str(hash_path.relative_to(ROOT)),
        "vector_count": len(vectors),
        "workloads": sorted(workloads),
        "patterns": sorted(patterns),
        "failures": failures,
        "independent_recomputation": "plain Python signed INT6 x signed INT8 with signed 32-bit wrap",
    }
    output = ROOT / "results/phase2_validation.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": report["status"], "vector_count": len(vectors), "failures": failures}, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
