from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tests' / 'test_velocity_fit.py'
text = '''"""The three readings must fit their row once velocity has real data."""
import unittest

from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot


class VelocityFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def _card(self, width: int, diameter: float):
        from alicat_console.ui.main_window import DeviceCard

        cfg = load_config("config.rig.json")
        device = cfg.devices[0]
        device.pipe_diameter_mm = diameter
        card = DeviceCard(device, 0, view_mode="list")
        card.resize(width, 116)
        card.show()
        self.app.processEvents()
        return card

    def test_every_reading_keeps_its_full_text(self):
        card = self._card(676, 3.18)
        snap = DeviceSnapshot(
            device_id=card.device.id, unit_id="B", online=True,
            setpoint=400.0, mass_flow=398.7, volumetric_flow=376.5,
            pressure=44.81, temperature=17.4, gas="CH4", gauge_zero=14.85)
        for _ in range(3):
            card.update_snapshot(snap, 400.0)
            self.app.processEvents()
        for name in ("temp_label", "pressure_label", "velocity_label"):
            label = getattr(card, name)
            self.assertGreaterEqual(
                label.width(), label.sizeHint().width(),
                f"{name} was squeezed: {label.text()!r}")
            self.assertNotIn("\u2026", label.text())
        self.assertIn("m/s", card.velocity_label.text())
        card.close()

    def test_velocity_is_dash_without_a_diameter(self):
        card = self._card(676, 0.0)
        snap = DeviceSnapshot(
            device_id=card.device.id, unit_id="B", online=True,
            setpoint=400.0, mass_flow=398.7, volumetric_flow=376.5,
            pressure=44.81, temperature=17.4, gas="CH4", gauge_zero=14.85)
        card.update_snapshot(snap, 400.0)
        self.assertEqual(card.velocity_label.text(), "\u2014")
        card.close()
'''
p.write_text(text, encoding='utf-8')
print('velocity fit test written')