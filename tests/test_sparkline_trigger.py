"""The sparkline repaints on new samples only, never on a repeat."""
import collections
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "trend-test")


class SparklineTrigger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication, QWidget

        from alicat_console.config import load_config
        from alicat_console.ui.device_card import DeviceCard

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        device = [d for d in load_config(None).devices if d.enabled][0]
        cls.card = DeviceCard(device, 0, "COM1", [], "list", 2.0, 60.0)
        cls.card.resize(599, 116)
        cls.card.show()
        cls.app.processEvents()
        cls.updates = 0
        original = QWidget.update

        def counting(self, *args):
            # The card hands the samples to its chart, so the repaint lands on
            # the chart widget rather than on the card itself.
            if self is cls.card or self is getattr(cls.card, "trend", None):
                cls.updates += 1
            return original(self, *args)

        cls._original_update = original
        QWidget.update = counting

    @classmethod
    def tearDownClass(cls):
        from PySide6.QtWidgets import QWidget

        QWidget.update = cls._original_update
        cls.card.close()

    def test_new_sample_repaints_and_repeat_does_not(self):
        from alicat_console.ui.trend import TrendPoint

        history = collections.deque(maxlen=40)
        type(self).updates = 0
        for index in range(3):
            history.append(TrendPoint(float(index), 100.0, 100.0))
            self.card.set_trend(history)
        self.assertEqual(type(self).updates, 3,
                         "each new sample must repaint the sparkline once")
        type(self).updates = 0
        for _ in range(5):
            self.card.set_trend(history)
        self.assertEqual(type(self).updates, 0,
                         "re-attaching the same history must not repaint")


if __name__ == "__main__":
    unittest.main()