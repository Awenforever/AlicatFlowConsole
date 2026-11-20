"""Scan-apply regressions: new port, own range, unchecked means off."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.discovery import DiscoveredDevice, parse_setpoint_query


class SetpointQueryTests(unittest.TestCase):
    def test_range_and_unit_from_ls(self):
        self.assertEqual(parse_setpoint_query("F +000.00 +000.00 12 SCCM"),
                         (12.0, "SCCM"))
        self.assertEqual(parse_setpoint_query("A +002.00 +000.00 500 SCCM"),
                         (500.0, "SCCM"))

    def test_unparsable_is_none(self):
        self.assertEqual(parse_setpoint_query(""), (None, ""))
        self.assertEqual(parse_setpoint_query("A +1"), (None, ""))

    def test_zero_range_is_none(self):
        self.assertEqual(parse_setpoint_query("F +000.00 +000.00 0 SCCM"),
                         (None, "SCCM"))


class ApplySemanticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import time
        home = ROOT / "runtime" / ("scanapply-" + time.strftime("%H%M%S"))
        home.mkdir(parents=True, exist_ok=True)
        os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(home)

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
        for _ in range(6):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        # Leaving the engine thread alive makes the interpreter abort while
        # Qt tears down, which turns a green run into exit code 0xC0000409.
        cls.win._force_close = True
        cls.win.close()
        for _ in range(6):
            cls.app.processEvents()

    def test_new_port_device_is_added_and_old_ones_survive_disabled(self):
        before = {d.id: d for d in self.win.cfg.devices}
        item = DiscoveredDevice(
            port="COM11", description="PL2303GT", unit_id="F", gas="C2H4",
            decimals=2, setpoint_raw="F +000.00 +000.00 12 SCCM",
            full_scale=12.0, unit="SCCM",
        )
        self.win._apply_discovered_devices([item])
        after = {d.id: d for d in self.win.cfg.devices}
        new_id = next(iter(set(after) - set(before)))
        self.assertEqual(after[new_id].unit_id, "F")
        self.assertEqual(after[new_id].full_scale, 12.0)
        self.assertTrue(after[new_id].enabled)
        self.assertTrue(any(p.port == "COM11" for p in self.win.cfg.ports))
        for device_id in before:
            self.assertIn(device_id, after, "unchecked device must not vanish")
            self.assertFalse(after[device_id].enabled)
            port_ids = {p.id for p in self.win.cfg.ports}
            self.assertIn(after[device_id].port_id, port_ids,
                          "disabled device must keep a real port")


if __name__ == "__main__":
    unittest.main()
