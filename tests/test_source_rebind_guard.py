"""Rebinding a source column is refused while any meter is commanded or flowing."""
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(
    ROOT / "runtime" / ("live-" + time.strftime("%H%M%S")))
os.environ.setdefault("ALICAT_SIM_ANOMALY", "0")


class LiveFlowRebindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE
        from alicat_console.config import config_path, load_config, save_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        save_config(load_config(ROOT / "config.rig.json"), config_path())
        cls.win = MainWindow(load_config(config_path()), demo=False)
        cls.win.show()
        for _ in range(8):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(6):
            cls.app.processEvents()

    def _fake_snapshot(self, device_id, setpoint=0.0, flow=0.0):
        from alicat_console.models import DeviceSnapshot
        snapshot = DeviceSnapshot(device_id=device_id, unit_id="U", online=True,
                                  setpoint=setpoint, mass_flow=flow)
        self.win._last_snapshots[device_id] = snapshot

    def test_zero_flow_allows_rebinding(self):
        device = self.win._devices[0]
        self._fake_snapshot(device.id, 0.0, 0.0)
        for other in self.win._devices[1:]:
            self._fake_snapshot(other.id, 0.0, 0.0)
        self.assertEqual(self.win._live_flow_reason(), "")

    def test_nonzero_setpoint_blocks(self):
        device = self.win._devices[0]
        self._fake_snapshot(device.id, setpoint=5.0, flow=0.0)
        self.assertTrue(self.win._live_flow_reason())
        self.assertTrue(self.win._block_source_change("更换来源列", device.id))

    def test_measured_noise_does_not_block(self):
        # The operator's rule: only a commanded setpoint locks the columns;
        # a noisy measurement at rest is normal and must not.
        device = self.win._devices[0]
        for other in self.win._devices:
            self._fake_snapshot(other.id, setpoint=0.0, flow=0.0)
        self._fake_snapshot(device.id, setpoint=0.0,
                            flow=max(1.0, 0.01 * float(device.full_scale or 1.0)))
        self.assertEqual(self.win._live_flow_reason(), "")

    def test_change_device_source_refuses_while_commanded(self):
        device = self.win._devices[0]
        self._fake_snapshot(device.id, setpoint=3.0, flow=1.0)
        result = self.win.change_device_source(device.id, "B", "CH4 (sccm)",
                                               interactive=False)
        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
