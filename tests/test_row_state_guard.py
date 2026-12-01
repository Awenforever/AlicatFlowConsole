"""The row-state refresh must skip when idle and still fire on changes."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "row-state-test")


class RowStateRefresh(unittest.TestCase):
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
        cls.win.resize(1400, 860)
        cls.win.show()
        cls.win.load_excel(str(ROOT / "data" / "实验工况表.xlsx"))
        for _ in range(4):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def test_repeat_calls_are_skipped(self):
        win = type(self).win
        win._refresh_row_states()
        first = win._row_state_last
        win._refresh_row_states()
        self.assertEqual(win._row_state_last, first,
                         "a repeat refresh must be skipped, not recomputed")

    def test_selection_change_is_not_skipped(self):
        win = type(self).win
        win.select_index(0)
        delegate = win.table.itemDelegate()
        win.select_index(3)
        self.assertEqual(delegate.current_row, 3,
                         "moving the selection must reach the delegate")

    def test_supply_warning_is_not_skipped(self):
        from alicat_console.supply import SupplyWarning

        win = type(self).win
        win._refresh_row_states()
        win._supply_warnings[1] = SupplyWarning("warn", "供气偏低")
        win._refresh_row_states()
        self.assertIn(1, win.table.itemDelegate().warning_rows,
                      "a new supply warning must reach the delegate")
        win._supply_warnings.pop(1, None)
        win._refresh_row_states()
        self.assertNotIn(1, win.table.itemDelegate().warning_rows)

    def test_history_change_with_equal_size_is_not_skipped(self):
        win = type(self).win
        win.applied_history.clear()
        win.applied_history.add(1)
        win._refresh_row_states()
        self.assertIn(1, win.table.itemDelegate().statuses and
                      [i for i, s in win.table.itemDelegate().statuses.items()
                       if s.key == "history"] or [])
        win.applied_history.clear()
        win.applied_history.add(2)
        win._refresh_row_states()
        history_rows = [i for i, s in win.table.itemDelegate().statuses.items()
                        if s.key == "history"]
        self.assertEqual(history_rows, [2],
                         "a same-size history with another row must refresh")
        win.applied_history.clear()
        win._refresh_row_states()


if __name__ == "__main__":
    unittest.main()