"""One "is it flowing" rule for cards, rebind guards and the physics strip."""
import os, sys, unittest

ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.physics import FLOWING_FLOOR_PCT, is_flowing, physics_hint


class FlowingRule(unittest.TestCase):
    def test_none_is_not_flowing(self):
        self.assertFalse(is_flowing(None, 500.0))

    def test_zero_point_noise_is_not_flowing(self):
        # 0.5 % of 500 = 2.5, so readings under that are noise.
        self.assertFalse(is_flowing(1.0, 500.0))
        self.assertFalse(is_flowing(-1.0, 500.0))

    def test_real_flow_is_flowing(self):
        self.assertTrue(is_flowing(100.0, 500.0))
        self.assertTrue(is_flowing(-100.0, 500.0))

    def test_threshold_scales_with_full_scale(self):
        self.assertEqual(FLOWING_FLOOR_PCT, 0.5)
        self.assertFalse(is_flowing(0.4, 100.0))   # 0.5 floor
        self.assertTrue(is_flowing(0.6, 100.0))

    def test_degenerate_full_scale_does_not_crash(self):
        self.assertFalse(is_flowing(0.0, 0.0))
        self.assertTrue(is_flowing(1.0, 0.0))

    def test_physics_strip_uses_the_same_rule(self):
        quiet = physics_hint("CH4", 1.0, 0.4, 14.7, 22.0, 0.0, 500.0, None)
        self.assertEqual(quiet, ("", False))


if __name__ == "__main__":
    unittest.main()
