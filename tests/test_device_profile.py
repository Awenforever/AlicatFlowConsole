"""A profile is built from the device's own dictionary, never from a guess."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.device_profile import build_profile, tier_of


class ProfileTests(unittest.TestCase):
    def test_fields_and_units_come_from_the_dictionary(self):
        rows = [
            "B D05 005 Mass Flow  s decimal  7/2 012 02 SCCM",
            "B D01 001 Pressure  s decimal  7/2 012 02 PSIA",
        ]
        profile = build_profile({"firmware": "10v23.0-R24"}, rows)
        # the dictionary keys are lower-case variable names with a display name
        self.assertEqual(profile["fields"].get("mass flow"), "SCCM")
        self.assertEqual(profile["fields"].get("pressure"), "PSIA")
        self.assertEqual(profile["limits"].get("mass flow", {}).get("min", ""), "")
        self.assertIn("poll", profile["commands"])

    def test_gp_firmware_is_flagged(self):
        profile = build_profile({"firmware": "GP07R100"}, [])
        self.assertTrue(any("GP07" in n for n in profile["notes"]))

    def test_missing_dictionary_is_noted(self):
        profile = build_profile({}, [])
        self.assertTrue(profile["notes"])

    def test_write_tiers(self):
        self.assertEqual(tier_of("setpoint"), "safe")
        self.assertEqual(tier_of("tare"), "config")
        self.assertEqual(tier_of("address"), "danger")
        self.assertEqual(tier_of("unknown-command"), "danger")


if __name__ == "__main__":
    unittest.main()
