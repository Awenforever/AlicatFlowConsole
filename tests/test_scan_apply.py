"""Scan-apply regressions: new port, own range, unchecked means off."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.discovery import DiscoveredDevice, parse_ls_tail


class SetpointQueryTests(unittest.TestCase):
    def test_ls_tail_is_a_format_code_not_a_range(self):
        # 500 SCCM meter (MC-L-500, 2026-12-08 ustc-wmw COM4): the "12" is the
        # display width, so it must never be reported as the full scale.
        self.assertEqual(parse_ls_tail("B +000.00 +000.00 12 SCCM"),
                         (12.0, "SCCM"))
        self.assertNotEqual(parse_ls_tail("B +000.00 +000.00 12 SCCM")[0], 500.0)

    def test_unit_survives_without_a_code(self):
        self.assertEqual(parse_ls_tail("F +000.00 +000.00 0 SCCM"),
                         (0.0, "SCCM"))

    def test_unparsable_is_none(self):
        self.assertEqual(parse_ls_tail(""), (None, ""))
        self.assertEqual(parse_ls_tail("A +1"), (None, ""))

    def test_scan_never_claims_a_range(self):
        from alicat_console.discovery import DiscoveredDevice as _D
        dev = _D(port="COM4", description="", unit_id="B")
        self.assertIsNone(dev.full_scale)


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


class BackgroundReloadOnDeviceChange(unittest.TestCase):
    """A device change must not re-parse the workbook on the UI thread."""

    @classmethod
    def setUpClass(cls):
        import time

        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.ui.main_window import MainWindow

        home = ROOT / "runtime" / ("devreload-" + time.strftime("%H%M%S"))
        home.mkdir(parents=True, exist_ok=True)
        os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(home)
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cls.win = MainWindow(load_config(ROOT / "config.example.json"), demo=True)
        cls.win.resize(1400, 860)
        cls.win.show()
        cls.win.load_excel(str(ROOT / "data" / "实验工况表.xlsx"))
        for _ in range(4):
            cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        # Ignore any parse still in flight: it must not land on a dead window.
        cls.win._workbook_load_token = getattr(cls.win, "_workbook_load_token", 0) + 1
        cls.win._workbook_on_ready = None
        cls.win._force_close = True
        cls.win.close()
        for _ in range(4):
            cls.app.processEvents()

    def test_reload_is_scheduled_without_parsing_here(self):
        """The device-change reload must hand the parse to the helper thread.

        Delivery itself is covered by tests/test_async_open.py; here the
        contract is that this call does not parse on the UI thread."""
        import time

        win = type(self).win
        self.assertTrue(win.cfg.excel.path, "the fixture must have a workbook")
        before = getattr(win, "_workbook_load_token", 0)
        started = time.perf_counter()
        win._reload_workbook_in_background()
        blocked = time.perf_counter() - started
        self.assertLess(blocked, 0.1,
                        "scheduling the reload blocked for %.0f ms" % (blocked * 1000))
        self.assertEqual(getattr(win, "_workbook_load_token", 0), before + 1,
                         "exactly one parse must be scheduled")
        self.assertIsNotNone(getattr(win, "_workbook_on_ready", None),
                             "the scheduled parse must carry its callback")


if __name__ == "__main__":
    unittest.main()
