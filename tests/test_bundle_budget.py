"""The packaged bundle stays inside a size budget."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "dist" / "AlicatFlowConsole"

# Every megabyte here is a download for a lab machine.  150 MB leaves room for
# a Qt update without letting a stray dependency back in unnoticed.
BUDGET_MB = 150

DROPPED_FONTS = ("InvictusSansSC-Thin.ttf",
                 "InvictusSansSC-Ultralight.ttf",
                 "InvictusSansSC-Light.ttf")


class BundleBudget(unittest.TestCase):
    def setUp(self) -> None:
        if not APP.exists():
            self.skipTest("no packaged build in this checkout")

    def test_the_bundle_stays_within_budget(self) -> None:
        total = sum(p.stat().st_size for p in APP.rglob("*") if p.is_file())
        self.assertLess(total / 1e6, BUDGET_MB,
                        "bundle is %.1f MB (budget %d)" % (total / 1e6, BUDGET_MB))

    def test_unused_font_weights_are_not_shipped(self) -> None:
        fonts = APP / "_internal" / "assets" / "fonts"
        if not fonts.exists():
            self.fail("the bundle carries no fonts at all")
        names = {p.name for p in fonts.glob("*.ttf")}
        for dropped in DROPPED_FONTS:
            self.assertNotIn(dropped, names, "%s is still shipped" % dropped)
        self.assertIn("InvictusSansSC-Regular.ttf", names)
        self.assertIn("Inter-Regular.ttf", names)

    def test_heavy_optional_packages_are_excluded(self) -> None:
        internal = APP / "_internal"
        for package in ("PIL", "numpy", "scipy", "matplotlib", "pandas"):
            self.assertFalse((internal / package).exists(),
                             "%s is bundled again" % package)


if __name__ == "__main__":
    unittest.main()
