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
    def test_no_periodic_timer_survives_close(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication

        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        app.setStyle("Fusion")
        window = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
        for _ in range(3):
            app.processEvents()
        self.assertTrue(any(t.isActive() for t in window.findChildren(QTimer)),
                        "the window should normally run periodic timers")
        window._force_close = True
        window.close()
        for _ in range(6):
            app.processEvents()
        active = [t.interval() for t in window.findChildren(QTimer) if t.isActive()]
        self.assertEqual(active, [],
                         "a closed window must not keep waking the process")


if __name__ == "__main__":
    unittest.main()