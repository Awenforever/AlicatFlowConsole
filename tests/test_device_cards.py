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
        from alicat_console.ui.main_window import DeviceCard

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


if __name__ == "__main__":
    unittest.main()
