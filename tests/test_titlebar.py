"""Frameless chrome: traffic lights, edge hit testing, window wiring."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class EdgeTests(unittest.TestCase):
    def test_edges_and_corners(self):
        from PySide6.QtCore import Qt

        from alicat_console.ui.titlebar import edge_at

        self.assertEqual(edge_at(50, 1, 400, 300), Qt.TopEdge)
        self.assertEqual(edge_at(50, 299, 400, 300), Qt.BottomEdge)
        self.assertEqual(edge_at(1, 150, 400, 300), Qt.LeftEdge)
        self.assertEqual(edge_at(399, 150, 400, 300), Qt.RightEdge)
        self.assertEqual(edge_at(1, 1, 400, 300),
                         Qt.TopEdge | Qt.LeftEdge)
        self.assertIsNone(edge_at(200, 150, 400, 300))

    def test_tiny_window_does_not_produce_negative_sizes(self):
        from alicat_console.ui.titlebar import rects_for_grips

        for _rect, _edges in rects_for_grips(3, 3):
            self.assertTrue(True)
        rects = [rect for rect, _ in rects_for_grips(3, 3)]
        self.assertTrue(all(rect.width() >= 0 and rect.height() >= 0
                            for rect in rects))


class TitleBarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_lights_emit_their_actions(self):
        from alicat_console.ui.titlebar import TitleBar

        bar = TitleBar("t", "v")
        seen = []
        bar.close_requested.connect(lambda: seen.append("close"))
        bar.minimize_requested.connect(lambda: seen.append("min"))
        bar.maximize_requested.connect(lambda: seen.append("max"))
        bar.close_button.click()
        bar.minimize_button.click()
        bar.maximize_button.click()
        self.assertEqual(seen, ["close", "min", "max"])
        bar.deleteLater()

    def test_maximize_glyph_follows_state(self):
        from alicat_console.ui.titlebar import TitleBar

        bar = TitleBar("t")
        bar.set_maximized(True)
        self.assertEqual(bar.maximize_button._glyph, "restore")
        bar.set_maximized(False)
        self.assertEqual(bar.maximize_button._glyph, "maximize")
        bar.deleteLater()


class WindowChromeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)

    def _window(self):
        import time
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cfg = load_config(ROOT / "config.rig.json")
        window = MainWindow(cfg, demo=True)
        window.resize(1200, 800)
        window.show()
        for _ in range(4):
            self.app.processEvents()
        return window

    def test_custom_caption_is_installed(self):
        from PySide6.QtCore import Qt

        window = self._window()
        self.assertTrue(window.windowFlags() & Qt.FramelessWindowHint)
        self.assertIsNotNone(window._title_bar)
        self.assertEqual(window._title_bar.height(), 35)
        window._force_close = True
        window.close()

    def test_resizing_keeps_exactly_eight_grips(self):
        window = self._window()
        for width, height in ((900, 700), (1300, 900), (1100, 750)):
            window.resize(width, height)
            for _ in range(3):
                self.app.processEvents()
            self.assertEqual(len(window._grips), 8)
        window._force_close = True
        window.close()

    def test_maximize_to_work_area_matches_available_geometry(self):
        window = self._window()
        window.show()
        self.app.processEvents()
        window.maximize_to_work_area()
        self.app.processEvents()
        screen = window.screen()
        if screen is not None:
            self.assertEqual(window.geometry(), screen.availableGeometry())
        self.assertTrue(getattr(window, "_custom_max", False))
        window._force_close = True
        window.close()

    def test_maximize_toggle_uses_the_work_area(self):
        window = self._window()
        before = window.geometry()
        self.assertFalse(getattr(window, "_custom_max", False))
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertTrue(getattr(window, "_custom_max", False))
        screen = window.screen()
        if screen is not None:
            # A shell dock may reserve part of the screen; the window must
            # match the available geometry, not the raw screen.
            self.assertEqual(window.geometry(), screen.availableGeometry())
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertFalse(getattr(window, "_custom_max", False))
        self.assertEqual(window.geometry(), before)
        window._force_close = True
        window.close()

    def test_escape_hatch_keeps_the_native_caption(self):
        from PySide6.QtCore import Qt

        os.environ["ALICAT_UI_FRAMELESS"] = "0"
        try:
            window = self._window()
            self.assertIsNone(window._title_bar)
            self.assertFalse(window.windowFlags() & Qt.FramelessWindowHint)
            window._force_close = True
            window.close()
        finally:
            os.environ.pop("ALICAT_UI_FRAMELESS", None)


if __name__ == "__main__":
    unittest.main()
