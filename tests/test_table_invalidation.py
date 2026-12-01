"""After a renumber or an edit, the table must show the new truth."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "invalidate-test")


class TableShowsTheNewTruth(unittest.TestCase):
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
        mapping = next(m for m in cls.win.cfg.excel.mappings
                       if m.enabled and m.column)
        cls.mapping = mapping
        cls.column = cls.win._header_source_letters.index(mapping.column.upper())

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def _colour(self):
        item = type(self).win.table.item(1, type(self).column)
        self.assertIsNotNone(item)
        return item.background().color().name()

    def test_cell_colour_follows_the_device_order(self):
        win = type(self).win
        original = list(win.cfg.devices)
        before = self._colour()
        target = type(self).mapping.device_id
        others = [d for d in original if d.id != target]
        win.cfg.devices = others + [d for d in original if d.id == target]
        win._device_tints.clear()
        win._refresh_cell_styles()
        for _ in range(2):
            self.app.processEvents()
        moved = self._colour()
        win.cfg.devices = original
        win._device_tints.clear()
        win._refresh_cell_styles()
        for _ in range(2):
            self.app.processEvents()
        self.assertNotEqual(before, moved,
                            "a renumbered device must paint in another colour")
        self.assertEqual(self._colour(), before,
                         "restoring the order must restore the colour")

    def test_invalid_edit_surfaces_an_error_row(self):
        win = type(self).win
        win._refresh_row_states()
        delegate = win.table.itemDelegate()
        before = set(getattr(delegate, "error_rows", set()))
        row = win._condition_rows[0]
        item = win.table.item(row, type(self).column)
        self.assertIsNotNone(item)
        original = item.text()
        item.setText("-1")
        for _ in range(3):
            self.app.processEvents()
        win._refresh_row_states()
        after = set(getattr(delegate, "error_rows", set()))
        self.assertGreater(len(after), len(before),
                           "a negative target must show up as an error row")
        item.setText(original)
        for _ in range(3):
            self.app.processEvents()
        win._refresh_row_states()


if __name__ == "__main__":
    unittest.main()