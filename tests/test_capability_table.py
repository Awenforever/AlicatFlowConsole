"""Capability-table parsing and the settings dashboard readings.

Both layouts are taken from real frames captured on 100.97.69.64: a 2026
10v23 controller (new WIDTH layout) and two 2011 GP07 meters (min/max layout).
"""

from __future__ import annotations

import unittest

from alicat_console.protocol import data_table_unit, parse_data_table

NEW_LAYOUT = [
    "B D00 ID_ NAME______________________ TYPE_______ WIDTH NOTES___________________",
    "B D01 700 Unit ID                    string          1",
    "B D02 002 Abs Press                  s decimal     7/2 010 02 PSIA",
    "B D03 003 Flow Temp                  s decimal     7/2 002 02 `C",
    "B D04 004 Volu Flow                  s decimal     7/2 012 02 CCM",
    "B D05 005 Mass Flow                  s decimal     7/2 012 02 SCCM",
    "B D06 037 Mass Flow Setpt            s decimal     7/2 012 02 SCCM",
    "B D07 009 Mass Total 1               s decimal     9/1 006 02 Scm3",
    "B D08 703 Gas                        string          6",
]

OLD_LAYOUT = [
    "A D00  NAME_______ TYPE____ MinVAL_ MaxVAL_ UNITS__ ",
    "A D01  Identifier  char           A       Z       _ ",
    "A D02  Pressure    signed   +000.00 +160.00    PSIA ",
    "A D03  Temperature signed   -010.00 +050.00       C ",
    "A D04  Volumetric  signed   +00.000 +02.000     LPM ",
    "A D05  Mass        signed   +00.000 +02.000    SLPM ",
    "A D06  SetPoint    unsigned  00.000  02.000    SLPM ",
]


class DataTableTests(unittest.TestCase):
    def test_new_layout_units(self):
        table = parse_data_table(NEW_LAYOUT)
        self.assertEqual(table["mass flow"]["unit"], "SCCM")
        self.assertEqual(table["abs press"]["unit"], "PSIA")
        self.assertEqual(table["mass total"]["unit"], "Scm3")

    def test_new_layout_width_is_not_a_range(self):
        # "7/2" is the WIDTH column; the two codes after it are not min/max.
        table = parse_data_table(NEW_LAYOUT)
        self.assertEqual(table["mass flow"]["min"], "")
        self.assertEqual(table["mass flow"]["max"], "")

    def test_old_layout_keeps_range(self):
        table = parse_data_table(OLD_LAYOUT)
        self.assertEqual(table["mass"]["unit"], "SLPM")
        self.assertEqual(table["mass"]["max"], "+02.000")
        self.assertEqual(table["pressure"]["unit"], "PSIA")

    def test_control_bytes_do_not_break_names(self):
        rows = ["A D05 \x08 Mass \x08 signed   +00.000 +02.000    SLPM "]
        self.assertEqual(parse_data_table(rows)["mass"]["unit"], "SLPM")

    def test_data_table_unit_helper(self):
        self.assertEqual(data_table_unit(NEW_LAYOUT, "mass flow"), "SCCM")
        self.assertEqual(data_table_unit(OLD_LAYOUT, "mass"), "SLPM")
        self.assertEqual(data_table_unit(OLD_LAYOUT, "nonexistent"), "")


class DashboardFormatTests(unittest.TestCase):
    def test_missing_value_is_an_em_dash(self):
        from alicat_console.ui.compact_settings import SettingsDialog

        self.assertEqual(SettingsDialog._fmt_reading(None, None, "SLPM"), "\u2014")

    def test_magnitude_decides_decimals(self):
        from alicat_console.ui.compact_settings import SettingsDialog

        self.assertEqual(SettingsDialog._fmt_reading(0.1234, None, "SLPM"),
                         "0.123 SLPM")
        self.assertEqual(SettingsDialog._fmt_reading(1.234, None, "SLPM"),
                         "1.23 SLPM")
        self.assertEqual(SettingsDialog._fmt_reading(12.34, None, "SLPM"),
                         "12.3 SLPM")

    def test_fixed_decimals_and_missing_unit(self):
        from alicat_console.ui.compact_settings import SettingsDialog

        self.assertEqual(SettingsDialog._fmt_reading(14.789, 2, "PSIA"),
                         "14.79 PSIA")
        self.assertEqual(SettingsDialog._fmt_reading(1234567.8, 1, ""),
                         "1234567.8")

    def test_units_come_from_the_device_table(self):
        from alicat_console.models import DeviceSnapshot
        from alicat_console.ui.compact_settings import SettingsDialog

        snap = DeviceSnapshot(device_id="x", unit_id="A",
                              data_table=parse_data_table(OLD_LAYOUT))
        units = SettingsDialog._dashboard_units(snap)
        self.assertEqual(units["mass"], "SLPM")
        self.assertEqual(units["pressure"], "PSIA")
        self.assertEqual(units["setpoint"], "SLPM")

    def test_units_absent_without_a_table(self):
        from alicat_console.models import DeviceSnapshot
        from alicat_console.ui.compact_settings import SettingsDialog

        units = SettingsDialog._dashboard_units(
            DeviceSnapshot(device_id="x", unit_id="A"))
        self.assertEqual(units["mass"], "")


if __name__ == "__main__":
    unittest.main()
