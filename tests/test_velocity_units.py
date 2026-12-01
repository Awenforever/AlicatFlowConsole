"""Velocity must accept every flow unit the app can display."""
import os, sys, unittest

ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.units import FLOW_TO_SCCM
from alicat_console.ui.view_state import velocity_mps


class VelocityUnits(unittest.TestCase):
    def test_every_known_unit_produces_a_velocity(self):
        missing = [u for u in FLOW_TO_SCCM
                   if velocity_mps(1.0, u, 10.0) is None]
        self.assertEqual(missing, [],
                         "velocity is unavailable for " + ", ".join(missing))

    def test_equal_flows_in_equal_size_units_match(self):
        self.assertAlmostEqual(velocity_mps(1.0, "SCCM", 10.0),
                               velocity_mps(1.0, "NCCM", 10.0))
        self.assertAlmostEqual(velocity_mps(1.0, "SLPM", 10.0),
                               velocity_mps(1000.0, "SCCM", 10.0))

    def test_larger_unit_gives_larger_velocity(self):
        self.assertGreater(velocity_mps(1.0, "SCMH", 10.0),
                           velocity_mps(1.0, "SLPM", 10.0))

    def test_unknown_unit_and_bad_pipe_are_none(self):
        self.assertIsNone(velocity_mps(1.0, "XYZ", 10.0))
        self.assertIsNone(velocity_mps(1.0, "SLPM", 0.0))
        self.assertIsNone(velocity_mps(None, "SLPM", 10.0))


if __name__ == "__main__":
    unittest.main()
