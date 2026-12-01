"""Opening a workbook must not freeze the window while it parses."""
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "async-open-test")


class AsyncOpen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cls.win = MainWindow(load_config(ROOT / "config.example.json"), demo=True)
        cls.win.resize(1200, 800)
        cls.win.show()
        for _ in range(3):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def test_open_returns_at_once_and_delivers_with_interactive_flag(self):
        win = type(self).win
        seen = {}
        original = win._apply_workbook

        def spy(data, interactive=False, signature=None):
            seen["interactive"] = interactive
            seen["conditions"] = len(data.conditions)

        win._apply_workbook = spy
        try:
            started = time.perf_counter()
            win._open_workbook_async(str(ROOT / "data" / "实验工况表.xlsx"))
            blocked = time.perf_counter() - started
            self.assertLess(blocked, 0.1,
                            "the open call blocked for %.2f s" % blocked)
            deadline = time.time() + 25
            while time.time() < deadline and "conditions" not in seen:
                self.app.processEvents()
                time.sleep(0.01)
        finally:
            win._apply_workbook = original
        self.assertEqual(seen.get("interactive"), True,
                         "the import preview must be the interactive path")
        self.assertGreater(seen.get("conditions", 0), 100)
        self.assertFalse(win.statusBar().currentMessage(),
                         "the progress message must be cleared")

    def test_repeated_opens_do_not_accumulate_state(self):
        win = type(self).win
        widgets_before = len(self.app.allWidgets())
        seen = {"n": 0}
        original = win._apply_workbook
        win._apply_workbook = (
            lambda data, interactive=False, signature=None:
            seen.__setitem__("n", seen["n"] + 1))
        try:
            for _ in range(5):
                win._open_workbook_async(
                    str(ROOT / "data" / "实验工况表.xlsx"))
                deadline = time.time() + 20
                target = seen["n"] + 1
                while time.time() < deadline and seen["n"] < target:
                    self.app.processEvents()
                    time.sleep(0.01)
        finally:
            win._apply_workbook = original
        self.assertEqual(seen["n"], 5, "every open must deliver exactly once")
        self.assertEqual(len(self.app.allWidgets()), widgets_before,
                         "opening workbooks must not leave widgets behind")
        self.assertIsNone(getattr(win, "_workbook_on_ready", None),
                          "the pending callback must be cleared after delivery")

    def test_a_failed_parse_reports_and_clears_the_message(self):
        win = type(self).win
        win._open_workbook_async(str(ROOT / "runtime" / "no-such-book.xlsx"))
        deadline = time.time() + 15
        errors = []
        while time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
            errors = [e.message for e in win.log_panel.entries
                      if "Excel 读取失败" in e.message]
            if errors:
                break
        self.assertTrue(errors, "a missing file must be reported, not silent")
        self.assertFalse(win.statusBar().currentMessage())


if __name__ == "__main__":
    unittest.main()