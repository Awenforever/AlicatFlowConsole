"""Header-declared gas/unit, window containment and state colours."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alicat_console.header_truth import detect_gas, detect_unit  # noqa: E402


class HeaderTruthTests(unittest.TestCase):
    def test_gas_is_found_through_noise(self):
        for header, gas in (
            ("CH4 (SCCM)", "CH4"), ("ch4_sccm", "CH4"),
            ("甲烷流量 SCCM", "CH4"), ("C2H4 - sccm", "C2H4"),
            ("N2 250SCCM", "N2"), ("Air (SLPM)", "AIR"),
            ("CH4_COFLOW_SCCM", "CH4"), ("CO2 LPM", "CO2"),
            ("H2 SCCM", "H2"), ("Ar SLPM", "AR"),
        ):
            with self.subTest(header=header):
                self.assertEqual(detect_gas(header), gas)

    def test_a_header_without_a_species_stays_unknown(self):
        self.assertIsNone(detect_gas("流量 SCCM"))
        self.assertIsNone(detect_gas(""))
        self.assertIsNone(detect_gas("压力 kPa"))

    def test_c2h4_never_degrades_to_ch4(self):
        self.assertEqual(detect_gas("C2H4"), "C2H4")
        self.assertEqual(detect_gas("ETHYLENE"), "C2H4")

    def test_units_are_recognised(self):
        self.assertEqual(detect_unit("CH4 (SCCM)"), "SCCM")
        self.assertEqual(detect_unit("Air SLPM"), "SLPM")
        self.assertIsNone(detect_unit("CH4"))


class StatePaletteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE
        from alicat_console.ui.main_window import FlowGauge

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cls.Gauge = FlowGauge

    def test_alarm_is_red_and_deviation_is_amber(self):
        gauge = self.Gauge()
        gauge.set_values(100.0, 100.0, 500.0, 2.0, "sccm", "#2F6FED")
        self.assertEqual(gauge.tone_color(), "#2F6FED")
        gauge.set_alert_tone("warn")
        self.assertEqual(gauge.tone_color(), self.Gauge.WARN_COLOR)
        gauge.set_alert_tone("error")
        self.assertEqual(gauge.tone_color(), self.Gauge.ALARM_COLOR)
        self.assertNotEqual(self.Gauge.ALARM_COLOR, self.Gauge.WARN_COLOR)


class WindowContainmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.models import DeviceConfig
        from alicat_console.ui.main_window import DeviceCard

        cls.APP = sys.modules["PySide6.QtWidgets"].QApplication.instance()
        cls.DeviceCard = DeviceCard
        cls.device = DeviceConfig(
            id="t1", label="测试", gas="CH4", unit="SCCM", full_scale=500.0,
            decimals=3, unit_id="A", port_id="COM9", role="fuel",
        )
        os.environ.setdefault(
            "ALICAT_FLOW_CONSOLE_HOME",
            os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "runtime-containment"),
        )

    def test_a_large_deviation_stays_inside_the_dial(self):
        from alicat_console.models import DeviceSnapshot

        card = self.DeviceCard(self.device, 0, view_mode="grid")
        snap = DeviceSnapshot(device_id="t1", unit_id="A", online=True,
                              setpoint=475.0, mass_flow=295.0, gas="CH4")
        card.show()
        for _ in range(8):
            card.update_snapshot(snap, 475.0)
            card.gauge.repaint()          # the fractions update while painting
            self.APP.processEvents()
        low, high = card.gauge.window
        self.assertLessEqual(low, 295.0)
        self.assertGreaterEqual(high, 295.0)
        self.assertGreater(card.gauge.af, 0.02)   # arc still drawable
        card.deleteLater()


if __name__ == "__main__":
    unittest.main()

class CoFlowHeaderTests(unittest.TestCase):
    """A co-flow column must never declare carbon monoxide."""

    def test_co_flow_is_a_descriptor_not_a_gas(self):
        self.assertIsNone(detect_gas("co-flow"))
        self.assertIsNone(detect_gas("coflow"))

    def test_species_still_wins_next_to_the_descriptor(self):
        self.assertEqual(detect_gas("Air co-flow"), "AIR")
        self.assertEqual(detect_gas("CH4 co-flow"), "CH4")

    def test_real_carbon_monoxide_is_still_recognised(self):
        self.assertEqual(detect_gas("CO sccm"), "CO")
