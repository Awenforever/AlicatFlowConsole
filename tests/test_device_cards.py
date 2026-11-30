"""Card-level geometry and trend-window rules (Item 4 / 设备控制)."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

from alicat_console.ui.trend import FlowTrendChart, TrendPoint  # noqa: E402

APP = QApplication.instance() or QApplication([])


class TrendWindowTests(unittest.TestCase):
    def make(self, span: float, count: int = 20) -> FlowTrendChart:
        chart = FlowTrendChart("#2F6FED", window_s=60.0)
        step = span / max(1, count - 1)
        chart.set_history([
            TrendPoint(1000.0 + i * step, 1.0, 1.0, 24.0, True)
            for i in range(count)
        ])
        return chart

    def test_fresh_history_fills_the_plot(self):
        chart = self.make(2.0)
        x0, x1 = chart._window()
        self.assertAlmostEqual(x1 - x0, 2.0, places=5)

    def test_window_is_capped_at_configured_length(self):
        chart = self.make(240.0)
        x0, x1 = chart._window()
        self.assertAlmostEqual(x1 - x0, 60.0, places=5)

    def test_gap_without_data_does_not_widen_the_window(self):
        chart = FlowTrendChart("#2F6FED", window_s=60.0)
        chart.set_history([
            TrendPoint(1000.0, None, 5.0, 24.0, False),
            TrendPoint(1010.0, None, 5.0, 24.0, False),
            TrendPoint(1100.0, 5.0, 5.0, 24.0, True),
            TrendPoint(1102.0, 5.0, 5.0, 24.0, True),
        ])
        x0, x1 = chart._window()
        self.assertAlmostEqual(x1 - x0, 2.0, places=5)
        self.assertAlmostEqual(x1, 1102.0, places=5)

    def test_flat_values_still_center_the_trace(self):
        low, high = FlowTrendChart._range([0.0, 0.0])
        self.assertLess(low, 0.0)
        self.assertGreater(high, 0.0)


class CardGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.models import DeviceConfig
        from tests.legacy.legacy_device_card import DeviceCard

        APP.setStyle("Fusion")
        APP.setStyleSheet(APP_STYLE)
        cls.DeviceCard = DeviceCard
        cls.device = DeviceConfig(
            id="t1", label="测试", gas="CH4", unit="SCCM", full_scale=500.0,
            decimals=3, unit_id="A", port_id="COM9", role="fuel",
        )
        os.environ.setdefault(
            "ALICAT_FLOW_CONSOLE_HOME",
            os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "runtime-cardtest"),
        )

    def test_list_card_is_tall_enough_for_its_layout(self):
        card = self.DeviceCard(self.device, 0)
        card.resize(520, card.height())
        APP.processEvents()
        self.assertGreaterEqual(card.height(), card.layout().sizeHint().height())

    def test_gas_name_has_room_for_its_text(self):
        card = self.DeviceCard(self.device, 0)
        advance = card.gas_button.fontMetrics().horizontalAdvance(
            card.gas_button.text()
        )
        self.assertGreaterEqual(card.gas_button.minimumWidth(), advance)

    def test_offline_state_is_visible(self):
        card = self.DeviceCard(self.device, 0)
        card.update_snapshot(None, None, None)
        APP.processEvents()
        self.assertFalse(card.status_badge.isHidden())
        self.assertEqual(card.status_badge.text(), "离线")
        self.assertEqual(card.actual.text(), "—")


class CardInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alicat_console.app import APP_STYLE
        from alicat_console.models import DeviceConfig
        from tests.legacy.legacy_device_card import DeviceCard

        APP.setStyle("Fusion")
        APP.setStyleSheet(APP_STYLE)
        cls.DeviceCard = DeviceCard
        cls.device = DeviceConfig(
            id="t2", label="测试", gas="N2", unit="SCCM", full_scale=250.0,
            decimals=3, unit_id="C", port_id="COM8", role="diluent",
        )

    def make(self):
        card = self.DeviceCard(self.device, 1)
        card.resize(560, card.height())
        APP.processEvents()
        return card

    def test_link_bar_states(self):
        card = self.make()
        card.set_link_state("connecting")
        self.assertEqual(card._border._link, "connecting")
        self.assertEqual(card._pulse.state().name, "Running")
        card.set_link_state("online")
        self.assertEqual(card._border._link, "online")
        self.assertAlmostEqual(card._border.pulse, 1.0, places=3)
        card.set_link_state("offline")
        self.assertEqual(card._border._link, "offline")

    def test_settings_source_and_grip_are_present(self):
        card = self.make()
        row = card._top_row
        self.assertFalse(card.settings_btn.isHidden())
        self.assertFalse(card.source_btn.isHidden())
        self.assertIn("设备设置", card.settings_btn.toolTip())

    def test_edit_ring_never_touches_the_stylesheet(self):
        card = self.make()
        before = card.styleSheet()
        card._set_manual_editing(True)
        self.assertEqual(card.styleSheet(), before)
        self.assertTrue(card._border._editing)
        card._set_manual_editing(False)
        self.assertFalse(card._border._editing)


class InplaceDragTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        APP.setStyle("Fusion")
        APP.setStyleSheet(APP_STYLE)
        import os
        os.environ.setdefault(
            "ALICAT_FLOW_CONSOLE_HOME",
            os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "runtime-cardtest"),
        )
        cls.win = MainWindow(load_config(), demo=True, excel_path=str(
            os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "data", "实验工况表.xlsx")
        ))
        cls.win.show()
        APP.processEvents()
        # The window minimum is now wide enough for the grid, so the panel may
        # open in grid mode; this class is about the list row's drag, so ask
        # for the list explicitly instead of inheriting whatever wins the
        # width rule.
        cls.win._set_view_mode("list", persist=False)
        APP.processEvents()

    def test_drag_keeps_card_in_the_list_and_reorders(self):
        from PySide6.QtCore import QPoint, QPointF, QEvent, Qt
        from PySide6.QtGui import QMouseEvent

        board = self.win.card_board
        # Card ids come from the configuration that happens to be on this
        # machine (rig serials, demo names, ...), so take whatever the board
        # actually holds instead of a hard-coded id.
        for _ in range(80):
            if len(board._order) >= 2:
                break
            APP.processEvents()
        self.assertGreaterEqual(len(board._order), 2)
        first_id = board._order[0]
        card = board.cards[first_id]
        handle = card.drag_handle
        # A previous run persists its own order, so take the neighbouring
        # card relative to wherever the first card currently sits.
        start = board._order.index(first_id)
        for _ in range(40):
            if len(board.cards) >= 2:
                break
            APP.processEvents()
        self.assertGreaterEqual(len(board.cards), 2)
        following = [cid for cid in board._order[start + 1:] if cid in board.cards]
        preceding = [cid for cid in board._order[:start] if cid in board.cards]
        self.assertTrue(following or preceding)
        target_card = board.cards[(following or preceding)[0]]
        press_global = handle.mapToGlobal(QPoint(8, 8))
        press = QMouseEvent(
            QEvent.Type.MouseButtonPress, QPointF(8, 8),
            QPointF(press_global), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
        )
        QApplication.sendEvent(handle, press)
        self.assertEqual(board._pending_drag_id, first_id)
        move_global = target_card.mapToGlobal(target_card.rect().center())
        move = QMouseEvent(
            QEvent.Type.MouseMove, QPointF(8, 20),
            QPointF(move_global), Qt.NoButton, Qt.LeftButton, Qt.NoModifier,
        )
        QApplication.sendEvent(handle, move)
        self.assertEqual(board._dragging_id, first_id)
        self.assertIs(card.parentWidget(), board)   # never leaves the slot
        # Hysteresis: the destination must be held before it commits.
        board._drag_candidate_at -= 0.2
        QApplication.sendEvent(handle, move)
        APP.processEvents()
        self.assertNotEqual(board._order.index(first_id), start)
        release = QMouseEvent(
            QEvent.Type.MouseButtonRelease, QPointF(8, 20),
            QPointF(move_global), Qt.LeftButton, Qt.NoButton, Qt.NoModifier,
        )
        QApplication.sendEvent(handle, release)
        self.assertIsNone(board._dragging_id)
        self.assertFalse(card._drag_active)

    @classmethod
    def tearDownClass(cls):
        cls.win.stop_worker()
        cls.win.session.close()
        cls.win.close()


class LogRowAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alicat_console.app import APP_STYLE
        from alicat_console.ui.log_panel import LogPanel

        APP.setStyle("Fusion")
        APP.setStyleSheet(APP_STYLE)
        cls.panel = LogPanel()
        cls.panel.resize(900, 300)
        cls.panel.show()
        cls.panel.append("INFO", "设备连接：CH4 · 在线", "10:14:20")
        cls.panel.append("COND", "应用成功：101.325kPa，耗时 266 ms", "10:14:21")
        APP.processEvents()

    def _labels(self):
        from PySide6.QtWidgets import QLabel

        rows = []
        for row in self.panel._row_widgets:
            labels = {
                lab.objectName(): lab for lab in row.findChildren(QLabel)
                if lab.objectName() in ("logTime", "logBadge", "logMessage")
            }
            if labels:
                rows.append((row, labels))
        return rows

    def test_stamp_badge_and_message_share_one_axis(self):
        rows = self._labels()
        self.assertTrue(rows)
        for row, labels in rows:
            stamp = labels["logTime"]
            badge = labels["logBadge"]
            message = labels["logMessage"]
            text_h = message.fontMetrics().height()
            inset = message.contentsMargins().top()
            first_line_center = (
                message.mapTo(row, message.rect().topLeft()).y()
                + inset + text_h / 2
            )
            badge_center = (
                badge.mapTo(row, badge.rect().topLeft()).y()
                + badge.height() / 2
            )
            stamp_center = (
                stamp.mapTo(row, stamp.rect().topLeft()).y()
                + stamp.height() / 2
            )
            self.assertLessEqual(abs(first_line_center - badge_center), 1.5)
            self.assertLessEqual(abs(stamp_center - badge_center), 1.5)


if __name__ == "__main__":
    unittest.main()


class CardUnitTests(unittest.TestCase):
    """One unit per card: list row, dial and full-scale caption must agree."""

    @classmethod
    def setUpClass(cls):
        from tests.legacy.legacy_device_card import DeviceCard, _fmt_flow

        cls.DeviceCard = DeviceCard
        cls.fmt_flow = staticmethod(_fmt_flow)

    def _device(self, unit="SCCM"):
        from alicat_console.config import DeviceConfig

        return DeviceConfig(id="d1", label="N2", gas="N2", unit=unit,
                            full_scale=500.0, decimals=3, unit_id="C",
                            port_id="COM9", role="unknown")

    def _snap(self, unit_label, actual=0.018, setpoint=0.026):
        from alicat_console.models import DeviceSnapshot

        return DeviceSnapshot(device_id="d1", unit_id="C", online=True,
                              gas="N2", setpoint=setpoint, mass_flow=actual,
                              pressure=101.3, temperature=24.0,
                              unit_label=unit_label)

    def test_list_row_follows_the_readback_unit(self):
        card = self.DeviceCard(self._device("SCCM"), 0, view_mode="list")
        card.resize(600, 0)
        card.update_snapshot(self._snap("SLPM"), 0.026)
        APP.processEvents()
        self.assertEqual(card.unit.text(), "slpm")
        self.assertEqual(card.setpoint_unit.text(), "slpm")
        card.deleteLater()

    def test_grid_caption_matches_its_dial(self):
        card = self.DeviceCard(self._device("SCCM"), 0, view_mode="grid")
        card.resize(340, 260)
        card.set_grid_height(260)
        card.update_snapshot(self._snap("SLPM"), 0.026)
        APP.processEvents()
        self.assertTrue(card.grid_range.text().endswith("slpm"))
        self.assertEqual(card.gauge.unit, "slpm")
        card.deleteLater()

    def test_small_readings_get_three_decimals(self):
        self.assertEqual(self.fmt_flow(0.012), "0.012")
        self.assertEqual(self.fmt_flow(0.0), "0.000")
        self.assertEqual(self.fmt_flow(47.5), "47.5")
