"""A negative reading turns red and clears with the sign in the same update."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from alicat_console.models import DeviceConfig, DeviceSnapshot
from tests.legacy.legacy_device_card import DeviceCard


def snapshot(actual):
    return DeviceSnapshot(device_id="d1", unit_id="A", online=True,
                          setpoint=0.0, mass_flow=actual, gas="CH4")


class NegativeSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.device = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM",
                                  full_scale=500.0, decimals=2, unit_id="A",
                                  port_id="COM1", role="fuel")

    def _card(self, mode="list"):
        card = DeviceCard(self.device, 0, view_mode=mode)
        card.resize(330, 260)
        return card

    def test_the_number_leaves_red_with_the_sign(self):
        card = self._card()
        for value in (0.0, 0.0, 0.0):
            card.update_snapshot(snapshot(value), 0.0)
        card.update_snapshot(snapshot(-2.0), 0.0)
        self.assertEqual(card.actual_sign.text(), "-")
        self.assertEqual(card._actual_color, "#C0322F")
        card.update_snapshot(snapshot(0.0), 0.0)
        self.assertEqual(card.actual_sign.text(), "")
        self.assertNotEqual(card._actual_color, "#C0322F")
        self.assertFalse(getattr(card, "_spike_shown", False))
        card.deleteLater()

    def test_going_negative_and_back_never_keeps_a_stale_red(self):
        card = self._card()
        for value in (0.0, -0.3, -1.1, 0.0):
            card.update_snapshot(snapshot(value), 0.0)
        self.assertEqual(card.actual_sign.text(), "")
        self.assertNotEqual(card._actual_color, "#C0322F")
        card.deleteLater()

    def test_grid_gauge_reports_negative_in_paint(self):
        card = self._card("grid")
        card.update_snapshot(snapshot(-4.0), 0.0)
        self.assertLess(card.gauge.actual, 0)
        card.deleteLater()


if __name__ == "__main__":
    unittest.main()
