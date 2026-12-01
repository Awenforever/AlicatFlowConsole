"""A cell must paint in the colour its device has *now*."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(ROOT / "runtime" / "tint-test")


class DeviceTintFollowsTheOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cls.win = MainWindow(load_config(ROOT / "config.example.json"), demo=True)
        cls.win.resize(1200, 800)
        cls.win.show()
        for _ in range(3):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def test_colour_change_forces_a_new_brush(self):
        win = type(self).win
        devices = list(win.cfg.devices)
        first_id = devices[0].id
        before = win._device_tint(first_id)
        # Simulate a scan that renumbers the devices.
        win.cfg.devices = [devices[1], devices[0]] + devices[2:]
        after = win._device_tint(first_id)
        self.assertIsNot(before, after,
                         "a renumbered device must not keep the old brush")
        win.cfg.devices = devices
        win._device_tint(first_id)

    def test_same_device_twice_shares_one_brush(self):
        win = type(self).win
        device_id = win.cfg.devices[0].id
        self.assertIs(win._device_tint(device_id), win._device_tint(device_id))


if __name__ == "__main__":
    unittest.main()