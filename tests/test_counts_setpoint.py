"""Old firmware takes a scaled integer setpoint: '<unit> <counts>'."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.protocol import ProtocolError, build_setpoint_counts


class CountSetpointTests(unittest.TestCase):
    def test_matches_flowvision_exactly(self):
        # Recovered from FlowVision's serial log for the He unit (2 slpm):
        # 0.123 slpm went out as "A 3936" and 0.100 as "A 3200".
        self.assertEqual(build_setpoint_counts("A", 0.123, 2.0), "A 3936")
        self.assertEqual(build_setpoint_counts("A", 0.100, 2.0), "A 3200")
        self.assertEqual(build_setpoint_counts("A", 0.0, 2.0), "A 0")

    def test_scales_with_full_scale(self):
        # The 250 slpm unit uses the same 64000 counts across its range.
        self.assertEqual(build_setpoint_counts("E", 12.5, 250.0), "E 3200")
        self.assertEqual(build_setpoint_counts("E", 250.0, 250.0), "E 64000")

    def test_refuses_without_full_scale(self):
        with self.assertRaises(ProtocolError):
            build_setpoint_counts("A", 0.1, 0.0)

    def test_negative_is_clamped(self):
        self.assertEqual(build_setpoint_counts("A", -1.0, 2.0), "A 0")


if __name__ == "__main__":
    unittest.main()
