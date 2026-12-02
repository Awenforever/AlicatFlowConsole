"""A button must keep its own colours when Qt makes it the default one."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton


def darkest_ink(button):
    """Smallest RGB sum inside the button: its text colour."""
    image = button.grab().toImage()
    ink = 999
    for y in range(image.height()):
        for x in range(image.width()):
            colour = image.pixelColor(x, y)
            if colour.alpha() < 20:
                continue
            ink = min(ink, colour.red() + colour.green() + colour.blue())
    return ink


class DefaultButtonKeepsItsInk(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        from pathlib import Path

        cls.root = Path(__file__).resolve().parents[1]
        from alicat_console.app import APP_STYLE

        cls.app.setStyleSheet(APP_STYLE)

    def make_dialog(self):
        from alicat_console.config import load_config
        from alicat_console.ui.compact_settings import SettingsDialog

        dialog = SettingsDialog(load_config(None), [], None,
                                stats_provider=lambda: {},
                                snapshot_for=lambda *_: None)
        dialog.setAttribute(Qt.WA_DontShowOnScreen, True)
        dialog.show()
        for _ in range(4):
            self.app.processEvents()
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(dialog.close)
        return dialog

    def test_a_ghost_button_stays_dark_as_default(self) -> None:
        dialog = self.make_dialog()
        ghost = next(b for b in dialog.findChildren(QPushButton)
                     if b.objectName() != "primary" and b.text() == "取消")
        before = darkest_ink(ghost)
        ghost.setDefault(True)
        for _ in range(4):
            self.app.processEvents()
        after = darkest_ink(ghost)
        self.assertLess(after, 260,
                        "a defaulted ghost button turned into white-on-blue (ink %d -> %d)"
                        % (before, after))

    def test_the_primary_button_is_still_blue(self) -> None:
        dialog = self.make_dialog()
        primary = next(b for b in dialog.findChildren(QPushButton)
                       if b.objectName() == "primary")
        image = primary.grab().toImage()
        middle = image.pixelColor(image.width() // 2, 2)
        self.assertLess(middle.red(), 120, "the confirm button lost its blue fill")
        self.assertGreater(middle.blue(), 200)


if __name__ == "__main__":
    unittest.main()