"""Damaged frames must be rejected, never reported as a gas or a decimal count."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.protocol import ProtocolError, parse_frame


class FrameIntegrityTests(unittest.TestCase):
    def test_clean_frame_still_parses(self):
        frame = parse_frame("F +014.82 +017.33 +000.00 +000.00 +000.00   C2H4", "F")
        self.assertEqual(frame.gas, "C2H4")
        self.assertAlmostEqual(frame.pressure, 14.82, places=2)

    def test_embedded_junk_is_rejected(self):
        # The exact shape seen on the rig: a mangled frame whose tail still
        # looks like a gas name.
        with self.assertRaises(ProtocolError):
            parse_frame("F +014.82 +017.33 -000.0&Z\u0007\u0007r\u0007\u0007H4", "F")

    def test_replacement_character_is_rejected(self):
        with self.assertRaises(ProtocolError):
            parse_frame("F +000.00 +00.000 +00.0 \ufffd", "F")

    def test_gas_token_must_be_alphanumeric(self):
        with self.assertRaises(ProtocolError):
            parse_frame("F +014.82 +017.33 +000.00 +000.00 +000.00   C2H4$$", "F")

    def test_unknown_but_clean_tail_is_fine(self):
        frame = parse_frame("F +014.82 +017.33 +000.00 +000.00 +000.00", "F")
        self.assertEqual(frame.gas, "")


if __name__ == "__main__":
    unittest.main()
