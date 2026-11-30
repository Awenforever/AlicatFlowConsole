import sys, os, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.fast_card import FastDeviceCard

app = QApplication.instance() or QApplication([])


class FastCardTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config(None)
        self.card = FastDeviceCard(self.cfg.devices[0], 0, "COM1", [])

    def test_gas_menu_is_lazy(self):
        self.assertEqual(len(self.card._gas_menu.actions()), 0)
        self.card._gas_menu.aboutToShow.emit()
        self.assertGreater(len(self.card._gas_menu.actions()), 0)
        self.assertFalse(self.card._gas_menu.actions()[0].isSeparator())

    def test_setpoint_submit_signal(self):
        seen = []
        self.card.manual_setpoint_requested.connect(lambda d, t: seen.append((d, t)))
        self.card.setpoint_box.input.setText("12.500")
        self.card.setpoint_box.input.returnPressed.emit()
        self.assertEqual(seen, [(self.cfg.devices[0].id, "12.500")])

    def test_settings_and_source_signals(self):
        seen = []
        self.card.configure_requested.connect(seen.append)
        self.card.source_pick_requested.connect(seen.append)
        self.card.settings_btn.click()
        self.card.source_btn.activated.emit()
        self.assertEqual(seen, [self.cfg.devices[0].id, self.cfg.devices[0].id])

    def test_trend_and_unit(self):
        self.card.set_trend([])
        self.card.set_unit("SLPM")
        self.assertEqual(self.card.unit_text, "SLPM")


if __name__ == "__main__":
    unittest.main()
