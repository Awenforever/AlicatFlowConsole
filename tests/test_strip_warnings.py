"""What the card strip says beyond the standard-condition verdict."""
from __future__ import annotations

import unittest

from alicat_console.models import DeviceConfig, DeviceSnapshot
from alicat_console.physics import noise_pct, workpoint_pct
from alicat_console.ui.view_state import (
    NOISE_WARN_PCT, WORKPOINT_HIGH_PCT, WORKPOINT_LOW_PCT,
    build_device_view_state,
)


def device(**kwargs):
    base = dict(id="d1", label="CH4", gas="CH4", unit="SCCM",
                full_scale=500.0, decimals=2, unit_id="A", port_id="COM9",
                pipe_diameter_mm=3.18)
    base.update(kwargs)
    return DeviceConfig(**base)


def snapshot(mass, pressure=14.81, temperature=18.2):
    return DeviceSnapshot(device_id="d1", unit_id="A", online=True,
                          setpoint=mass, mass_flow=mass,
                          volumetric_flow=mass * 0.944,
                          pressure=pressure, temperature=temperature,
                          gas="CH4")


class WorkpointTests(unittest.TestCase):
    def test_percent_of_full_scale(self):
        self.assertAlmostEqual(workpoint_pct(250.0, 500.0), 50.0)
        self.assertIsNone(workpoint_pct(None, 500.0))
        self.assertIsNone(workpoint_pct(10.0, 0.0))

    def test_noise_needs_enough_points(self):
        self.assertIsNone(noise_pct([1.0, 2.0], 500.0))
        spread = noise_pct([400.0, 400.1, 399.9, 400.2, 399.8], 500.0)
        self.assertIsNotNone(spread)
        self.assertLess(spread, 1.0)


class StripWarningTests(unittest.TestCase):
    def test_a_healthy_reading_has_no_warning(self):
        state = build_device_view_state(device(), snapshot(250.0))
        self.assertFalse(state.physics_warning)
        self.assertNotIn("工作点", state.physics_hint)

    def test_low_workpoint_is_flagged(self):
        state = build_device_view_state(device(), snapshot(10.0))
        self.assertTrue(state.physics_warning)
        self.assertIn("偏低", state.physics_hint)

    def test_high_workpoint_is_flagged(self):
        state = build_device_view_state(device(), snapshot(495.0))
        self.assertIn("偏高", state.physics_hint)

    def test_noisy_reading_is_flagged(self):
        recent = [250.0, 300.0, 200.0, 310.0, 190.0, 280.0, 210.0]
        state = build_device_view_state(device(), snapshot(250.0),
                                        recent=recent)
        self.assertIn("波动", state.physics_hint)

    def test_missing_bore_is_mentioned_while_flowing(self):
        state = build_device_view_state(device(pipe_diameter_mm=0.0),
                                        snapshot(250.0))
        self.assertIn("需填管径", state.physics_hint)

    def test_missing_bore_is_silent_when_idle(self):
        state = build_device_view_state(device(pipe_diameter_mm=0.0),
                                        snapshot(0.0))
        self.assertNotIn("需填管径", state.physics_hint)

    def test_warnings_come_before_the_running_point_note(self):
        state = build_device_view_state(device(), snapshot(10.0))
        self.assertTrue(state.physics_hint.startswith("工作点"))


if __name__ == "__main__":
    unittest.main()