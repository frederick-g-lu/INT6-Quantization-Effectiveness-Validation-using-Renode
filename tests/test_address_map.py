#!/usr/bin/env python3
"""Static integration check: firmware and Renode must name one fabric base."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]


def test_firmware_and_renode_use_one_fabric_base():
    project = root / "tflm_project"
    driver = (project / "include/fpga_driver.h").read_text()
    repl = (project / "mobilenet_inference/eos-s3-fpga.repl").read_text()
    firmware_base = int(re.search(r"#define FPGA_BASE\s+0x([0-9A-Fa-f]+)", driver).group(1), 16)
    renode_base = int(re.search(r"fabric: Python\.PythonPeripheral @ sysbus 0x([0-9A-Fa-f]+)", repl).group(1), 16)
    assert firmware_base == renode_base == 0x40020000, (hex(firmware_base), hex(renode_base))
