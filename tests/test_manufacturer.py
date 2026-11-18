"""Manufacturer block parsing: model and serial come from the device."""
from __future__ import annotations

import unittest

from alicat_console.protocol import parse_manufacturer


NEW_FIRMWARE = [
    "B  M00 ALICAT SCIENTIFIC",
    "B  M01 www.alicat.com",
    "B  M04 Model Number MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA,GAS:Ch4,WP:145,DP:14.5,SW.25",
    "B  M05 Serial Number 565229",
    "B  M09 Software Revision 10v23.0-R24",
]

OLD_FIRMWARE = [
    "A M0  Alicat Scientific Inc.  ",
    "A M4  Mdl MC-2SLPM-D          ",
    "A M5  Serial No.  66740 ",
    "A M8  Software GP07R100",
]


class ManufacturerTests(unittest.TestCase):
    def test_new_firmware_block(self):
        info = parse_manufacturer(NEW_FIRMWARE)
        self.assertEqual(info["serial"], "565229")
        self.assertIn("MC-L-500", info["model"])
        self.assertEqual(info["firmware"], "10v23.0-R24")

    def test_old_firmware_rows_inside_the_data_table(self):
        info = parse_manufacturer(OLD_FIRMWARE)
        self.assertEqual(info["model"], "MC-2SLPM-D")
        self.assertEqual(info["serial"], "66740")
        self.assertEqual(info["firmware"], "GP07R100")

    def test_control_bytes_do_not_hide_the_nameplate(self):
        rows = ["E M4 \x08 Mdl MCR-250SLPM-D", "E M5 \x08 Serial No. 61953"]
        info = parse_manufacturer(rows)
        self.assertEqual(info["model"], "MCR-250SLPM-D")
        self.assertEqual(info["serial"], "61953")

    def test_data_rows_are_ignored(self):
        rows = ["A D05  Mass  signed  +00.000 +02.000  SLPM"]
        self.assertEqual(parse_manufacturer(rows), {})

    def test_missing_model_still_returns_the_serial(self):
        info = parse_manufacturer(["A M5 Serial Number 42"])
        self.assertEqual(info["serial"], "42")
        self.assertNotIn("model", info)


if __name__ == "__main__":
    unittest.main()