"""Pressure display unit: software conversion only, never a device write."""
from __future__ import annotations

import unittest

from alicat_console.units import (
    PSI_TO_KPA, convert_pressure, format_pressure, normalize_pressure_unit,
)


class PressureUnitTests(unittest.TestCase):
    def test_default_is_psia(self):
        self.assertEqual(normalize_pressure_unit(""), "PSIA")
        self.assertEqual(normalize_pressure_unit("whatever"), "PSIA")

    def test_kpa_aliases(self):
        for alias in ("kPa", "kpa", "KPA", "kpaa"):
            self.assertEqual(normalize_pressure_unit(alias), "kPa")

    def test_conversion_matches_the_standard_factor(self):
        self.assertAlmostEqual(convert_pressure(14.6959, "kPa"),
                               101.325, places=2)
        self.assertAlmostEqual(convert_pressure(1.0, "kPa"), PSI_TO_KPA,
                               places=6)
        self.assertEqual(convert_pressure(14.81, "PSIA"), 14.81)

    def test_format_keeps_two_decimals_in_psia_and_one_in_kpa(self):
        self.assertEqual(format_pressure(14.81, "PSIA"), "14.81 PSIA")
        self.assertEqual(format_pressure(14.81, "kPa"), "102.1 kPa")

    def test_missing_reading_is_an_em_dash(self):
        self.assertEqual(format_pressure(None, "kPa"), "\u2014")
        self.assertEqual(format_pressure(None), "\u2014")

    def test_config_carries_no_pressure_unit_switch(self):
        # The console shows kPa unconditionally; a config field would imply a
        # setting that no longer exists.
        from alicat_console.models import AppConfig

        self.assertFalse(hasattr(AppConfig(), "ui_pressure_unit"))


if __name__ == "__main__":
    unittest.main()