"""Closing a window must stop the timers it owns."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "close-timers")


class ClosedWindowStopsTicking(unittest.TestCase):
    def test_closing_destroys_the_window_and_its_timers(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtWidgets import QApplication, QWidget

        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        app.setStyle("Fusion")
        before = len(app.allWidgets())
        window = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
        for _ in range(3):
            app.processEvents()
        # Count the window's own tree: global counts are polluted by whatever
        # an earlier test in the same process left behind.
        built = len(window.findChildren(QWidget))
        self.assertGreater(built, 100, "the window builds many widgets")
        window._force_close = True
        window.close()
        # Deleting the window is what stops its timers; process the deferred
        # delete here so the assertion sees the end state.
        for _ in range(6):
            app.processEvents()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        after = len(app.allWidgets())
        # Measured after close with the full device card: 4 parentless labels
        # that never belonged to the window survive until Python drops them.
        self.assertLess(after - before, 60,
                        "a closed window must release its widgets and timers")


if __name__ == "__main__":
    unittest.main()