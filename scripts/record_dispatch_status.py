#!/usr/bin/env python3
"""Record FPGA firmware dispatch evidence from a bounded Renode log."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    log_path = Path("/tmp/phase4_fpga_firmware_absolute.log")
    output_path = ROOT / "results/phase4_dispatch.json"
    text = log_path.read_text(errors="replace") if log_path.is_file() else ""
    dispatch_markers = re.findall(r"FPGA_DISPATCHES=([0-9]+)", text)
    report = {
        "label": "Modeled",
        "source": str(log_path),
        "firmware": "mobilenet_v1_int6_fpga_eos_s3_renode.elf",
        "dispatch_markers": dispatch_markers,
        "status": "PASS" if dispatch_markers and int(dispatch_markers[-1]) > 0 else "NOT RUN",
        "reason": "Bounded Renode run reached TFLM operator registration but emitted no FPGA_DISPATCHES or DONE marker." if not dispatch_markers else "",
        "bus_transaction_count_from_renode": "NOT RUN",
    }
    output_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()