#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import tempfile
import time
from pathlib import Path

import pexpect

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("S0", "S1", "S1b", "S2")
INTRINSIC_ARM = "intrinsic_known_answer"


def run_arm(arm: str) -> dict:
    elf = ROOT / ("tflm_project/benchmarks/intrinsic_known_answer.elf" if arm == INTRINSIC_ARM else f"tflm_project/benchmarks/phase3_{arm}.elf")
    uart = Path(f"/tmp/phase3_{arm}_uart.log")
    uart.unlink(missing_ok=True)
    log_path = ROOT / "results/logs" / f"phase3_{arm}_renode.log"
    with tempfile.TemporaryDirectory(prefix=f"phase3_{arm}_renode_") as directory:
        repl = Path(directory) / "eos-s3-fpga.repl"
        repl.write_text((ROOT / "tflm_project/mobilenet_inference/eos-s3-fpga-dot-product.repl").read_text().replace('filename: "tflm_project/mobilenet_inference/fpga_accelerator.py"', f'filename: "{ROOT / "tflm_project/mobilenet_inference/fpga_accelerator.py"}"'))
        rescue = Path(directory) / "phase3.resc"
        rescue.write_text("\n".join(["mach add \"EOS\"", f"machine LoadPlatformDescription @{repl}", f"sysbus LoadELF @{elf} true", "sysbus WriteDoubleWord 0xE000ED08 0x60000000", f' uart CreateFileBackend "{uart}" true'.strip(), "start"]) + "\n")
        with log_path.open("w") as log:
            child = pexpect.spawn("renode", ["--console", "--disable-xwt", "-P", "-1", str(rescue)], encoding="utf-8", timeout=1)
            child.logfile = log
            deadline = time.monotonic() + 30
            marker = None
            while time.monotonic() < deadline:
                if uart.is_file():
                    text = uart.read_text(errors="replace")
                    pattern = r"INTRINSIC_KNOWN_ANSWER_(PASS|FAIL)" if arm == INTRINSIC_ARM else rf"PHASE3_{arm}_(PASS|FAIL)"
                    match = re.search(pattern, text)
                    if match:
                        marker = match.group(1)
                        child.sendline("quit")
                        break
                try:
                    child.expect([r"Unhandled exception", r"Could not find file", r"ERROR", pexpect.EOF], timeout=1)
                    if child.match and child.match.group(0) != "":
                        child.sendline("quit")
                        break
                except pexpect.TIMEOUT:
                    continue
            else:
                child.sendline("quit")
            try:
                child.expect(pexpect.EOF, timeout=5)
            except pexpect.TIMEOUT:
                child.terminate(force=True)
    return {"arm": arm, "elf": str(elf.relative_to(ROOT)), "uart": str(uart), "marker": marker or "NOT RUN", "status": "PASS" if marker == "PASS" else "NOT RUN", "log": str(log_path.relative_to(ROOT))}


def main() -> None:
    results = [run_arm(arm) for arm in ARMS] + [run_arm(INTRINSIC_ARM)]
    vector_count = len(json.loads((ROOT / "results/golden_vectors.json").read_text())["vectors"])
    report = {"label": "Modeled", "status": "PASS" if all(item["status"] == "PASS" for item in results) else "NOT RUN", "golden_vector_count": vector_count, "golden_source": "results/golden_vectors.json", "arms": results}
    (ROOT / "results/phase3_renode.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()