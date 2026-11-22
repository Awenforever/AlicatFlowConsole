"""Regressions for the layout defects reported after the enlarged-card review."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig, DeviceSnapshot  # noqa: E402

DEVICE = DeviceConfig(id="b", label="CH4", gas="CH4", unit="SCCM",
                      full_scale=500.0, decimals=2, unit_id="B",
                      port_id="COM12", role="fuel")


def make_app():
    from PySide6.QtWidgets import QApplication

    from alicat_console.app import APP_STYLE

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)
    return app


class LayoutRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()

    def _grid_card(self, width_cells=1.8):
        from alicat_console.ui.main_window import DeviceCard

        card = DeviceCard(DEVICE, 0, view_mode="grid")
        width = int(round(300 * width_cells))
        card.setFixedWidth(width)
        card.set_grid_height(int(round(width * 222 / 300)))
        card.show()
        card.set_ui_scale(width_cells)
        for _ in range(6):
            card.update_snapshot(DeviceSnapshot(
                device_id="b", unit_id="B", online=True, gas="CH4",
                setpoint=0.0, mass_flow=0.0, pressure=14.8,
                temperature=24.0), 100.0)
            self.app.processEvents()
        return card

    def test_full_scale_label_never_overlaps_the_mini_dial(self):
        card = self._grid_card(1.8)
        self.assertLessEqual(card.mini.geometry().bottom(),
                             card.grid_range.geometry().top(),
                             "mini dial and full-scale label overlap")
        card.deleteLater()

    def test_painted_dial_stays_just_above_its_label(self):
        import math

        card = self._grid_card(1.0)
        mini = card.mini
        label = card.grid_range
        h, w = mini.height(), mini.width()
        painted_bottom = (mini.y() + 0.58 * h
                          + 0.46 * min(w, h) * math.sin(math.radians(60)))
        metrics = label.fontMetrics()
        text_top = label.y() + (label.height() - metrics.height()) / 2
        gap = text_top - painted_bottom
        self.assertGreaterEqual(gap, 0.0,
                            f"dial paints into the label by {-gap:.1f}px")
        self.assertLess(gap, 12.0, f"dial sits {gap:.1f}px above its label")
        card.deleteLater()

    def test_unit_pill_grows_with_the_card(self):
        small = self._grid_card(1.0)
        big = self._grid_card(2.0)
        self.assertGreater(big.grid_setpoint_unit.height(),
                           small.grid_setpoint_unit.height())
        self.assertGreater(
            big.grid_setpoint_unit.font().pixelSize(),
            small.grid_setpoint_unit.font().pixelSize())
        small.deleteLater()
        big.deleteLater()

    def test_setpoint_input_is_tall_enough_for_its_font(self):
        card = self._grid_card(2.0)
        font = card.setpoint_box.input.font()
        self.assertGreaterEqual(card.setpoint_box.input.height(),
                                font.pixelSize() + 4)
        card.deleteLater()

    def test_drag_handle_grows_with_the_card(self):
        small = self._grid_card(1.0)
        big = self._grid_card(2.0)
        self.assertGreater(big.drag_handle.width(), small.drag_handle.width())
        small.deleteLater()
        big.deleteLater()


class SplitterTrackingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()

    def test_tiles_follow_the_available_width(self):
        """The essence of #15: a wider panel must widen the tiles."""
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        win = MainWindow(cfg, demo=True)
        win.show()
        for _ in range(8):
            self.app.processEvents()
        board = win.card_board
        if board.mode != "grid":
            win._force_close = True
            win.close()
            self.skipTest("config is not in grid mode")
        board._budget_width = lambda: 600
        board._sync_grid_heights(board._columns())
        narrow = [c.width() for c in board.cards.values()]
        board._budget_width = lambda: 1200
        board._sync_grid_heights(board._columns())
        wide = [c.width() for c in board.cards.values()]
        self.assertGreater(min(wide), min(narrow) + 200,
                           f"tiles did not follow the width: {narrow} -> {wide}")
        win._force_close = True
        win.close()


class EdgeCursorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = make_app()

    def test_no_window_wide_resize_cursor(self):
        from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        win = MainWindow(cfg, demo=True)
        win.show()
        for _ in range(8):
            self.app.processEvents()
        target = win.centralWidget()

        def move(point):
            event = QMouseEvent(QEvent.MouseMove, QPointF(point),
                                QPointF(target.mapToGlobal(point)),
                                Qt.NoButton, Qt.NoButton, Qt.NoModifier)
            self.app.sendEvent(target, event)
            self.app.processEvents()

        for point in (QPoint(win.width() - 2, win.height() // 2),
                      QPoint(win.width() // 2, win.height() // 2)):
            move(point)
            self.assertEqual(win.cursor().shape(), Qt.ArrowCursor,
                             "the window itself must never hold a resize cursor")
        win._force_close = True
        win.close()


if __name__ == "__main__":
    unittest.main()
