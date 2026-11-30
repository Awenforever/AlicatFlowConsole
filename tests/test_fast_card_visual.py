import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.fast_card import FastDeviceCard

app = QApplication.instance() or QApplication([])


class FastCardPaintTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config(None)

    def test_list_and_grid_paint_with_alarm_and_trend(self):
        for mode, size in (("list", (599, 116)), ("grid", (223, 165))):
            card = FastDeviceCard(self.cfg.devices[0], 0, "COM1", [], mode)
            card.resize(*size)
            card._alarms = ("流量偏差 4.1%",)
            card._tone = "warn"
            card._actual_value = 100.0
            card.set_trend([])
            card.show()
            app.processEvents()
            self.assertFalse(card.grab().isNull())
            card.close()

    def test_hover_animation_progress(self):
        card = FastDeviceCard(self.cfg.devices[0], 0, "COM1", [], "list")
        card._animate_hover(True)
        self.assertGreaterEqual(card._hover_progress, 0.0)
        card._animate_hover(False)


if __name__ == "__main__":
    unittest.main()
