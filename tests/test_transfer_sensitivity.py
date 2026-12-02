"""Regression checks for the analytical transfer-time sensitivity model."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from simulate_transfer_wallclock import estimate_for_dot_length


def test_long_dot_transfer_scenarios_can_dominate_cpu_estimate():
    estimate = estimate_for_dot_length(1024)

    assert estimate["groups_of_4"] == 256
    assert estimate["fpga_access_count_model"] == 520
    assert estimate["cpu_int8_us"] == pytest.approx((54.4, 60.8))
    assert estimate["cpu_int6_w6a8_us"] == pytest.approx((74.56, 80.96))
    transfer = estimate["transfer_us_by_wishbone_cycles_per_access"]
    assert transfer == pytest.approx({1: 52.0, 3: 156.0, 5: 260.0})
    assert transfer[3] > max(estimate["cpu_int8_us"])
    assert transfer[3] > max(estimate["cpu_int6_w6a8_us"])


def test_transfer_sensitivity_rejects_negative_workload():
    with pytest.raises(ValueError, match="non-negative"):
        estimate_for_dot_length(-1)
