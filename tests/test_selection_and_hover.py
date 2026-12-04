"""Colour and hover rules that the eye notices but no other test covers."""
import os
import re
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]


class SelectionColours(unittest.TestCase):
    """Light selection backgrounds must carry their own dark text colour."""

    def test_every_light_selection_background_has_a_text_colour(self) -> None:
        offenders = []
        for path in sorted((ROOT / "assets").glob("*.qss")) + [
                ROOT / "alicat_console" / "ui" / "theme.py"]:
            text = path.read_text(encoding="utf-8-sig")
            for block in re.split(r"[}]", text):
                if "selection-background-color" not in block:
                    continue
                match = re.search(r"selection-background-color:\s*([^;]+);", block)
                if match is None:
                    continue
                colour = match.group(1).strip().upper()
                if "selection-color" in block:
                    continue
                offenders.append((path.name, colour))
        self.assertEqual(offenders, [],
                         "selection background without a text colour: %r" % (offenders,))

    def test_the_palette_highlight_is_readable(self) -> None:
        from PySide6.QtGui import QPalette
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([])
        palette = app.palette()
        highlight = palette.color(QPalette.Highlight)
        text = palette.color(QPalette.HighlightedText)
        luminance = 0.299 * highlight.red() + 0.587 * highlight.green() + 0.114 * highlight.blue()
        text_luminance = 0.299 * text.red() + 0.587 * text.green() + 0.114 * text.blue()
        self.assertGreater(abs(luminance - text_luminance), 90,
                           "highlight %s and its text %s are too close" % (highlight.name(), text.name()))


class StuckHover(unittest.TestCase):
    """A dialog must not leave a toolbar button stuck in :hover."""

    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication, QDialog

        cls.app = QApplication.instance() or QApplication([])
        cls._exec = QDialog.exec
        QDialog.exec = lambda self: QDialog.Rejected

    @classmethod
    def tearDownClass(cls) -> None:
        from PySide6.QtWidgets import QDialog

        QDialog.exec = cls._exec

    def test_clear_stuck_hover_drops_the_under_mouse_flag(self) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QToolBar, QToolButton

        if getattr(self.app, "_flat_tooltip_controller", None) is not None:
            self.app._flat_tooltip_controller = None
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        window = MainWindow(load_config(None), demo=True)
        window.setAttribute(Qt.WA_DontShowOnScreen, True)
        window.show()
        self.addCleanup(setattr, window, "_force_close", True)
        self.addCleanup(window.close)
        for _ in range(3):
            self.app.processEvents()

        buttons = [b for bar in window.findChildren(QToolBar)
                   for b in bar.findChildren(QToolButton)]
        self.assertTrue(buttons, "the window has toolbar buttons")
        buttons[0].setAttribute(Qt.WA_UnderMouse, True)
        self.assertTrue(buttons[0].testAttribute(Qt.WA_UnderMouse))
        window._clear_stuck_hover()
        self.assertFalse(buttons[0].testAttribute(Qt.WA_UnderMouse),
                         "the hover flag survived, so the button keeps its tint")


if __name__ == "__main__":
    unittest.main()