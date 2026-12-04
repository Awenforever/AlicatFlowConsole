"""The subset faces must still cover everything the console can display."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "assets" / "fonts"
SUBSET = ROOT / "assets" / "fonts-subset"

FACES = ("InvictusSansSC-Regular.ttf", "InvictusSansSC-Medium.ttf",
         "InvictusSansSC-Semibold.ttf")


def _is_cjk(ch: str) -> bool:
    code = ord(ch)
    return (0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF
            or 0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF)


def displayed_characters() -> set:
    """Every character the app can put on screen from its own sources."""
    chars = set()
    for path in list((ROOT / "alicat_console").rglob("*.py")) + list((ROOT / "assets").glob("*.qss")):
        chars.update(ch for ch in path.read_text(encoding="utf-8-sig") if _is_cjk(ch))
    for name in ("config.example.json", "config.flat.example.json"):
        path = ROOT / name
        if path.exists():
            chars.update(ch for ch in path.read_text(encoding="utf-8-sig") if _is_cjk(ch))
    return chars


class SubsetFonts(unittest.TestCase):
    def setUp(self) -> None:
        try:
            import fontTools  # noqa: F401
        except ImportError:
            self.skipTest("fontTools is not installed")
        if not SUBSET.is_dir():
            self.skipTest("run tools/subset_fonts.py first")

    def test_every_face_has_a_subset(self) -> None:
        for name in FACES:
            self.assertTrue((SUBSET / name).exists(), "%s has no subset" % name)

    def test_the_subset_is_much_smaller(self) -> None:
        self.assertTrue(FONTS.is_dir())
        for name in FACES:
            full = (FONTS / name).stat().st_size
            small = (SUBSET / name).stat().st_size
            self.assertLess(small, full * 0.7,
                            "%s only shrank from %d to %d bytes" % (name, full, small))

    def test_the_subset_covers_every_displayed_character(self) -> None:
        from fontTools.ttLib import TTFont

        wanted = displayed_characters()
        self.assertGreater(len(wanted), 500)
        for name in FACES:
            font = TTFont(str(SUBSET / name), lazy=True)
            covered = set(font.getBestCmap() or {})
            missing = sorted(ch for ch in wanted if ord(ch) not in covered)
            font.close()
            self.assertEqual(missing, [],
                             "%s lost: %s" % (name, "".join(missing[:40])))


if __name__ == "__main__":
    unittest.main()
