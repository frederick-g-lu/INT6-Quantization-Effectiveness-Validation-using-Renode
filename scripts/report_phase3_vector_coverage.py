#!/usr/bin/env python3
"""Report every Phase 3 golden vector and required-case coverage."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    source = ROOT / "results/golden_vectors.json"
    vectors = json.loads(source.read_text())["vectors"]
    rows = []
    for index, vector in enumerate(vectors):
        pattern = vector["pattern"]
        if pattern == "all_min":
            content_type = "all -32 signed weights"
        elif pattern == "all_max":
            content_type = "all 31 signed weights"
        elif pattern == "alternating":
            content_type = "alternating edge pattern"
        elif pattern == "random":
            content_type = "random seed 20261001"
        else:
            content_type = "real model layer/filter weights with random activations"
        rows.append({
            "vector_index": index,
            "workload": vector["workload"],
            "layer": vector["layer"],
            "K": vector["K"],
            "content_type": content_type,
            "packed_code_count": vector["packed_code_count"],
            "padding_codes": vector["padding_codes"],
            "padding_included": vector["padding_included_in_packed_test"],
        })
    required = {
        "K=9 padded to 12": any(v["K"] == 9 and v["padding_codes"] == 3 for v in rows),
        "K=27 padded to 28": any(v["K"] == 27 and v["padding_codes"] == 1 for v in rows),
        "pointwise length": any(v["workload"].startswith("pointwise_") for v in rows),
        "K=1024": any(v["K"] == 1024 for v in rows),
        "edge patterns": any("edge pattern" in v["content_type"] or "all -32" in v["content_type"] or "all 31" in v["content_type"] for v in rows),
        "real model weights": any("real model" in v["content_type"] for v in rows),
    }
    report = {
        "label": "Analytical",
        "status": "PASS" if all(required.values()) else "FAIL",
        "source": str(source.relative_to(ROOT)),
        "vector_count": len(rows),
        "required_cases": required,
        "missing_cases": [name for name, present in required.items() if not present],
        "vectors": rows,
    }
    output = ROOT / "results/phase3_vector_coverage.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": report["status"], "vector_count": len(rows), "missing_cases": report["missing_cases"]}, indent=2))


if __name__ == "__main__":
    main()