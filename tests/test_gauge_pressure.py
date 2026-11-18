"""Gauge pressure: measured against the zero captured at start-up."""
from __future__ import annotations

import unittest

from alicat_console.models import DeviceConfig, DeviceSnapshot
from alicat_console.units import PSI_TO_KPA, format_gauge
from alicat_console.ui.view_state import build_device_view_state


def device():
    return DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM",
                        full_scale=500.0, decimals=2, unit_id="A",
                        port_id="COM9", pipe_diameter_mm=3.18)


def snapshot(pressure, zero):
    return DeviceSnapshot(device_id="d1", unit_id="A", online=True,
                          setpoint=0.0, mass_flow=0.0, volumetric_flow=0.0,
                          pressure=pressure, temperature=18.2, gas="CH4",
                          gauge_zero=zero)


class FormatGaugeTests(unittest.TestCase):
    def test_vented_rig_reads_zero(self):
        self.assertEqual(format_gauge(14.81, 14.81), "0.0 kPa")

    def test_pressurised_positive(self):
        # 30 psi above the vented reading = 206.8 kPa
        self.assertEqual(format_gauge(44.81, 14.81), "+206.8 kPa")

    def test_pumped_down_is_negative(self):
        # 20 kPa absolute against a 101 kPa zero
        zero = 101.325 / PSI_TO_KPA
        self.assertEqual(format_gauge(20.0 / PSI_TO_KPA, zero), "-81.3 kPa")

    def test_missing_zero_is_an_em_dash(self):
        self.assertEqual(format_gauge(14.81, None), "\u2014")
        self.assertEqual(format_gauge(None, 14.81), "\u2014")


class GaugeOnCardTests(unittest.TestCase):
    def test_state_carries_both_pressures(self):
        state = build_device_view_state(device(), snapshot(44.81, 14.81))
        # The card renders the sign in its own slot, so the text carries the
        # magnitude only and gauge_sign carries the sign.
        self.assertEqual(state.gauge_text, "206.8 kPa")
        self.assertEqual(state.gauge_sign, "+")
        self.assertEqual(state.absolute_text, f"{44.81 * PSI_TO_KPA:.1f} kPa")

    def test_without_a_zero_only_the_absolute_is_known(self):
        state = build_device_view_state(device(), snapshot(14.81, None))
        self.assertEqual(state.gauge_text, "\u2014")
        self.assertEqual(state.gauge_sign, "")
        self.assertIn("kPa", state.absolute_text)


class ZeroCaptureTests(unittest.TestCase):
    def _engine(self):
        from alicat_console.engine import Engine
        from alicat_console.models import AppConfig, PortConfig

        cfg = AppConfig(profile_name="t",
                        ports=[PortConfig(id="p", port="COM_NONE")],
                        devices=[device()])
        return Engine(cfg, bus=object())

    def test_zero_is_the_smallest_of_the_first_samples(self):
        engine = self._engine()
        for value in (14.83, 14.79, 14.85, 14.81, 14.80, 14.84):
            zero = engine._capture_zero("d1", value)
        self.assertAlmostEqual(zero, 14.79, places=3)

    def test_zero_is_frozen_after_the_window(self):
        engine = self._engine()
        for _ in range(6):
            engine._capture_zero("d1", 14.8)
        # A later, much lower reading must not move the reference.
        self.assertAlmostEqual(engine._capture_zero("d1", 5.0), 14.8, places=3)

    def test_no_pressure_means_no_zero_yet(self):
        engine = self._engine()
        self.assertIsNone(engine._capture_zero("d1", None))


if __name__ == "__main__":
    unittest.main()