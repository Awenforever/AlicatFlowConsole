"""Negative flow: red number and minus sign, but no alarm and no log line."""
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


class NegativeNotAnAlarmTests(unittest.TestCase):
    def test_negative_flow_raises_no_alarm(self):
        state = build_device_view_state(DEVICE, snap(-1.25), None, None, 2.0)
        self.assertEqual(state.alarms, ())
        self.assertEqual(state.status_tone, "ok")
        self.assertEqual(state.status_text, "在线")

    def test_zero_flow_is_quiet(self):
        state = build_device_view_state(DEVICE, snap(0.0), None, None, 2.0)
        self.assertEqual(state.alarms, ())
        self.assertEqual(state.status_tone, "ok")

    def test_positive_noise_is_quiet(self):
        state = build_device_view_state(DEVICE, snap(0.004), None, None, 2.0)
        self.assertEqual(state.alarms, ())


if __name__ == "__main__":
    unittest.main()
