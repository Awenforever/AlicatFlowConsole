"""Negative flow is an error state: badge, alert line, sign and colour agree."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig, DeviceSnapshot
from alicat_console.ui.view_state import build_device_view_state

DEVICE = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM",
                      full_scale=500.0, decimals=2, unit_id="A",
                      port_id="COM1", role="fuel")


def snap(actual, setpoint=0.0):
    return DeviceSnapshot(device_id="d1", unit_id="A", online=True,
                          setpoint=setpoint, mass_flow=actual, gas="CH4")


class NegativeStateTests(unittest.TestCase):
    def test_negative_flow_is_an_error_with_an_alarm_line(self):
        state = build_device_view_state(DEVICE, snap(-1.25), None, None, 2.0)
        self.assertEqual(state.status_tone, "error")
        self.assertEqual(state.status_text, "负流量")
        self.assertTrue(any("负流量" in line for line in state.alarms))

    def test_zero_flow_is_quiet_again(self):
        state = build_device_view_state(DEVICE, snap(0.0), None, None, 2.0)
        self.assertEqual(state.status_tone, "ok")
        self.assertFalse(any("负流量" in line for line in state.alarms))

    def test_small_positive_noise_is_not_an_error(self):
        state = build_device_view_state(DEVICE, snap(0.004), None, None, 2.0)
        self.assertEqual(state.status_tone, "ok")


if __name__ == "__main__":
    unittest.main()
