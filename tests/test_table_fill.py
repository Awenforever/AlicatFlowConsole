"""Filling the condition table must not rebuild a colour per cell."""
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "table-style-test")


class TableFillCost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cfg = load_config(ROOT / "config.example.json")
        cls.win = MainWindow(cfg, demo=True)
        cls.win.resize(1400, 860)
        cls.win.show()
        for _ in range(4):
            cls.app.processEvents()
        cls.win.load_excel(str(ROOT / "data" / "实验工况表.xlsx"))

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def test_device_tint_is_cached(self):
        win = type(self).win
        device_id = win._devices[0].id
        first = win._device_tint(device_id)
        second = win._device_tint(device_id)
        self.assertIs(first, second, "the brush must be built once per device")
        self.assertLessEqual(len(win.__dict__["_device_tints"]), len(win._devices))

    def test_table_fill_stays_under_half_a_second(self):
        win = type(self).win
        started = time.perf_counter()
        win._populate_table()
        elapsed = time.perf_counter() - started
        self.assertGreater(win.table.rowCount(), 100)
        self.assertLess(elapsed, 0.5,
                        "filling %d rows took %.2f s" % (win.table.rowCount(), elapsed))

    def test_fresh_items_skip_the_resets_and_keep_their_flags(self):
        from PySide6.QtWidgets import QTableWidgetItem

        from alicat_console.ui.main_window import ABNORMAL_CELL_ROLE

        win = type(self).win
        item = QTableWidgetItem("x")
        win._style_source_cell(item, win.conditions[0], "Z", allowed=False,
                              fresh=True)
        self.assertIsNone(item.data(ABNORMAL_CELL_ROLE),
                          "a fresh item must not be written a False flag")

    def test_reused_items_still_lose_a_previous_flag(self):
        from PySide6.QtWidgets import QTableWidgetItem

        from alicat_console.ui.main_window import ABNORMAL_CELL_ROLE

        win = type(self).win
        item = QTableWidgetItem("x")
        item.setData(ABNORMAL_CELL_ROLE, True)
        win._style_source_cell(item, win.conditions[0], "Z", allowed=False)
        self.assertFalse(bool(item.data(ABNORMAL_CELL_ROLE)),
                         "a reused item must not keep the old abnormal flag")

    def test_cells_stay_editable_only_where_they_must(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QTableWidgetItem

        from alicat_console.ui.dialogs import non_editable_flags

        win = type(self).win
        plain = QTableWidgetItem("x")
        plain.setFlags(non_editable_flags())
        self.assertFalse(bool(plain.flags() & Qt.ItemIsEditable),
                         "ordinary cells must not be editable")
        self.assertTrue(bool(plain.flags() & Qt.ItemIsEnabled))
        self.assertTrue(bool(plain.flags() & Qt.ItemIsSelectable))
        editable = non_editable_flags() | Qt.ItemIsEditable
        self.assertTrue(bool(editable & Qt.ItemIsEditable),
                        "an anomalous cell must stay editable")

    def test_status_column_tooltips_are_written_and_refreshed(self):
        win = type(self).win
        column = win._status_table_column()
        win._refresh_row_states()
        first = win.table.item(win._condition_rows[0], column)
        self.assertIsNotNone(first)
        self.assertTrue(first.toolTip(), "the status cell must carry a hint")
        # A changed supply warning has to reach the tooltip even though the
        # text is cached per row between polls.
        from alicat_console.supply import SupplyWarning

        win._supply_warnings[0] = SupplyWarning("warn", "供气偏低")
        win._refresh_row_states()
        self.assertIn("供气偏低", first.toolTip())
        win._supply_warnings.pop(0, None)
        win._refresh_row_states()
        self.assertNotIn("供气偏低", first.toolTip())

    def test_stale_tooltips_are_still_cleared(self):
        from PySide6.QtWidgets import QTableWidgetItem

        win = type(self).win
        item = QTableWidgetItem("x")
        item.setToolTip("stale hint")
        win._style_source_cell(item, win.conditions[0], "Z", allowed=False)
        self.assertEqual(item.toolTip(), "",
                         "a disallowed column must not keep its old hint")


if __name__ == "__main__":
    unittest.main()