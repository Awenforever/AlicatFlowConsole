"""Header unit detection must know every flow unit the app can display."""
import os, sys, unittest

ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.header_truth import FLOW_UNITS, detect_unit
from alicat_console.units import FLOW_UNITS as APPEARANCE_UNITS


class HeaderUnitVocabulary(unittest.TestCase):
    def test_every_displayable_unit_is_a_header_token(self):
        # SLM is an alias of SLPM and is intentionally not a header token, so a
        # header never reports the alias instead of the canonical name.
        missing = [u for u in APPEARANCE_UNITS
                   if u != "SLM" and u not in FLOW_UNITS]
        self.assertEqual(missing, [])

    def test_alias_is_not_a_header_token(self):
        self.assertNotIn("SLM", FLOW_UNITS)

    def test_detection_still_works(self):
        self.assertEqual(detect_unit("CH4 (SLPM)"), "SLPM")
        self.assertEqual(detect_unit("air sccm"), "SCCM")
        self.assertIsNone(detect_unit("nothing here"))


if __name__ == "__main__":
    unittest.main()
