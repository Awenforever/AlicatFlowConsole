"""A tooltip must not survive the dialog it was hovering over."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog


class TooltipClearsOnDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls._exec = QDialog.exec
        QDialog.exec = lambda self: QDialog.Rejected

    @classmethod
    def tearDownClass(cls) -> None:
        QDialog.exec = cls._exec

    def make(self):
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        # Each window installs its own controller on the application; a
        # previous test's one is a deleted C++ object, so start from scratch.
        if getattr(self.app, "_flat_tooltip_controller", None) is not None:
            self.app._flat_tooltip_controller = None
        win = MainWindow(load_config(None), demo=True)
        win.setAttribute(Qt.WA_DontShowOnScreen, True)
        win.show()
        for _ in range(4):
            self.app.processEvents()
        self.addCleanup(setattr, win, "_force_close", True)
        self.addCleanup(win.close)
        return win

    def test_hide_now_takes_a_visible_tooltip_down(self) -> None:
        self.make()
        controller = getattr(self.app, "_flat_tooltip_controller", None)
        self.assertIsNotNone(controller, "the window installs a tooltip controller")
        controller.popup.show_text("打开全局设置", QPoint(60, 60))
        self.app.processEvents()
        self.assertTrue(controller.popup.isVisible())
        controller.hide_now()
        self.app.processEvents()
        self.assertFalse(controller.popup.isVisible(),
                         "hide_now must take the pill down")
        self.assertEqual(controller._pending_text, "")

    def test_opening_a_dialog_clears_the_tooltip(self) -> None:
        win = self.make()
        controller = getattr(self.app, "_flat_tooltip_controller", None)
        controller.popup.show_text("打开全局设置", QPoint(60, 60))
        self.app.processEvents()
        self.assertTrue(controller.popup.isVisible())
        win.open_settings()
        self.app.processEvents()
        self.assertFalse(controller.popup.isVisible(),
                         "the pill stayed on screen over a closed dialog")


if __name__ == "__main__":
    unittest.main()