"""Sustained polling must not grow the buffers without bound."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "bounded-test")
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")


class BoundedBuffers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cls.win = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
        cls.win.setAttribute(Qt.WA_DontShowOnScreen, True)
        cls.win.resize(1200, 800)
        cls.win.show()
        for _ in range(6):
            cls.app.processEvents()
        cls.win._accept_worker_signals = True
        cls.win.connected = True

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def _snapshots(self, tick):
        from alicat_console.models import DeviceSnapshot

        devices = list(self.win._devices)[:3]
        return [DeviceSnapshot(device_id=d.id, unit_id=d.unit_id, gas="CH4",
                               pressure=21.5, temperature=22.3,
                               mass_flow=100.0 + (tick % 40) * 0.5,
                               setpoint=100.0, volumetric_flow=10.0,
                               online=True, latency_ms=10.0, total=1.0)
                for d in devices]

    def test_trend_history_is_capped(self):
        cap = self.win._trend_capacity()
        for tick in range(cap + 200):
            self.win.on_snapshots(self._snapshots(tick))
        for device_id, history in self.win._trend_history.items():
            self.assertLessEqual(len(history), cap,
                                 "%s history grew past its cap" % device_id)
            self.assertIsNotNone(history.maxlen)

    def test_polling_does_not_repeat_the_same_line(self):
        # Warm up first: the first snapshots legitimately produce one-time
        # notices (auto-detected precision, unset bore).
        for tick in range(100):
            self.win.on_snapshots(self._snapshots(tick))
        before = len(self.win.log_panel.entries)
        for tick in range(100, 400):
            self.win.on_snapshots(self._snapshots(tick))
        messages = [e.message for e in self.win.log_panel.entries[before:]]
        duplicates = [m for m in set(messages) if messages.count(m) > 1]
        self.assertEqual(duplicates, [],
                         "the same event must not fill the log every poll")
        self.assertLessEqual(len(messages), 20,
                             "steady polling should log state changes only")
        self.assertLessEqual(len(self.win.log_panel.entries),
                             self.win.log_panel.max_entries)


if __name__ == "__main__":
    unittest.main()