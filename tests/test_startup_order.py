"""The splash must be built after the font and the widget style are ready."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StartupOrder(unittest.TestCase):
    def setUp(self) -> None:
        self.source = (ROOT / "alicat_console" / "app.py").read_text(encoding="utf-8-sig")

    def test_font_is_installed_before_the_splash_is_created(self) -> None:
        font = self.source.find("install_chinese_font()")
        splash = self.source.find("StartupSplash()")
        self.assertGreater(font, 0, "app.py no longer installs the font")
        self.assertGreater(splash, 0, "app.py no longer creates a splash")
        self.assertLess(font, splash,
                        "the splash is created before the font: its title paints "
                        "in the fallback face, which changes the start-up animation")

    def test_widget_style_is_set_before_the_splash(self) -> None:
        style = self.source.find('app.setStyle("Fusion")')
        splash = self.source.find("StartupSplash()")
        self.assertLess(style, splash, "the splash is styled by the platform theme")


if __name__ == "__main__":
    unittest.main()