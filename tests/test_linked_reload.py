"""A linked-workbook reload may not freeze the window."""
import os
import shutil
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "async-reload-test")


class LinkedReloadIsBackground(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cls.book = ROOT / "runtime" / "async-reload-book.xlsx"
        cls.book.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "data" / "实验工况表.xlsx", cls.book)
        cls.win = MainWindow(load_config(ROOT / "config.example.json"), demo=True)
        cls.win.resize(1400, 860)
        cls.win.show()
        cls.win.load_excel(str(cls.book))
        for _ in range(4):
            cls.app.processEvents()
        cls.win._source_linked = True
        cls.win._source_sync_guard = 0.0

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def test_reload_returns_at_once_and_still_applies(self):
        win = type(self).win
        before = len([e for e in win.log_panel.entries if "链接同步" in e.message])
        started = time.perf_counter()
        win._reload_linked_source()
        blocked = time.perf_counter() - started
        self.assertLess(blocked, 0.1,
                        "the reload call blocked the UI thread for %.2f s" % blocked)
        deadline = time.time() + 20
        applied = False
        while time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
            seen = len([e for e in win.log_panel.entries if "链接同步" in e.message])
            if seen > before:
                applied = True
                break
        self.assertTrue(applied, "the background reload never reached the table")
        self.assertGreater(len(win.conditions), 100)


if __name__ == "__main__":
    unittest.main()