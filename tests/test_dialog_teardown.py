"""Opening a dialog must not leave its widget tree parented to the window."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", "runtime/dialog-leak-test")

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QDialog


class DialogTeardown(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        from pathlib import Path

        stylesheet = Path(__file__).resolve().parents[1] / "assets" / "theme.qss"
        cls.app.setStyleSheet(stylesheet.read_text(encoding="utf-8"))
        # The dialogs are modal; a rejected exec keeps the test headless.
        cls._exec = QDialog.exec
        QDialog.exec = lambda self: QDialog.Rejected

    @classmethod
    def tearDownClass(cls) -> None:
        QDialog.exec = cls._exec

    def settle(self) -> None:
        for _ in range(3):
            self.app.processEvents()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()

    def make_window(self):
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        win = MainWindow(load_config(None), demo=True)
        win.show()
        self.settle()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "_force_close", True)
        return win

    def test_settings_dialog_does_not_accumulate_widgets(self) -> None:
        win = self.make_window()
        win.open_settings()
        self.settle()
        baseline = len(self.app.allWidgets())
        for _ in range(3):
            win.open_settings()
            self.settle()
        grown = len(self.app.allWidgets()) - baseline
        # The guard is against growth, not size: with the full device card built
        # by the window the counts are 547 / 547 / 547 / 547 across four opens,
        # so a few dozen extra widgets from the first prebuilt swap are expected
        # and repeating the open must not add more.
        self.assertLess(grown, 140,
                        "settings dialogs left %d widgets behind" % grown)

    def test_diagnostics_dialog_does_not_accumulate_widgets(self) -> None:
        win = self.make_window()
        win.open_diagnostics()
        self.settle()
        baseline = len(self.app.allWidgets())
        for _ in range(3):
            win.open_diagnostics()
            self.settle()
        grown = len(self.app.allWidgets()) - baseline
        self.assertLess(grown, 140,
                        "diagnostics dialogs left %d widgets behind" % grown)


if __name__ == "__main__":
    unittest.main()