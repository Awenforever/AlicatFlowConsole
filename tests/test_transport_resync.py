"""Frame re-alignment: a stray byte must not look like a wrong unit."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.transport import SerialTransport


class ResyncTests(unittest.TestCase):
    def test_stray_prefix_is_dropped(self):
        line = "wF +014.82 +017.73 +000.00 +000.00 +000.00   C2H4"
        fixed, changed = SerialTransport.resync_line(line, "F")
        self.assertTrue(changed)
        self.assertTrue(fixed.startswith("F +014.82"))

    def test_clean_line_is_untouched(self):
        line = "F +014.82 +017.73 +000.00 +000.00 +000.00   C2H4"
        fixed, changed = SerialTransport.resync_line(line, "F")
        self.assertFalse(changed)
        self.assertEqual(fixed, line)

    def test_other_units_frame_is_not_taken(self):
        # A reply that belongs to another unit must stay visible as a mismatch.
        line = "A +014.86 +017.56 +00.000 +00.000 00.000     He"
        fixed, changed = SerialTransport.resync_line(line, "F")
        self.assertFalse(changed)
        self.assertEqual(fixed, line)

    def test_letter_inside_gas_name_is_not_a_frame_start(self):
        line = "Z\x00Z\x00H4"
        fixed, changed = SerialTransport.resync_line(line, "F")
        self.assertFalse(changed)

    def test_second_occurrence_is_used(self):
        line = "??F +014.82 +017.73 +0.00 +0.00 +0.00 C2H4"
        fixed, changed = SerialTransport.resync_line(line, "F")
        self.assertTrue(changed)
        self.assertTrue(fixed.startswith("F +014.82"))


if __name__ == "__main__":
    unittest.main()
