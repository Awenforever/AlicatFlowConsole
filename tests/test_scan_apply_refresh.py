"""Scan-apply refresh + daemon profile sync (2026-12-17).

Two defects from the ustc-wmw GUI run:
  * a placeholder device (A = CH4 500 SCCM) donated its label/unit/range to a
    real He unit with the same letter, producing a nonsense card;
  * applying a scan left the built-in daemon on the old profile, so the window
    never connected until it was restarted.
"""
from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.discovery import DiscoveredDevice
from alicat_console.models import AppConfig, DeviceConfig, PortConfig


def _scan_pc(unit, gas, unit_text, decimals, port="COM3"):
    return DiscoveredDevice(port=port, description="", unit_id=unit, gas=gas,
                            unit=unit_text, decimals=decimals,
                            setpoint_raw=f"{unit} +000.00 +000.00 12 {unit_text}")


class ScanApplyRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = ROOT / "runtime" / ("scanrefresh-" + time.strftime("%H%M%S"))
        home.mkdir(parents=True, exist_ok=True)
        os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(home)
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)

    def _window(self, cfg):
        from alicat_console.ui.main_window import MainWindow

        win = MainWindow(cfg, demo=False)
        win.connect_clicked = lambda: None   # no serial worker in these tests
        win.show()
        for _ in range(4):
            self.app.processEvents()
        return win

    def _close(self, win):
        try:
            win._force_close = True
            win.close()
            for _ in range(4):
                self.app.processEvents()
        except Exception:
            pass

    def test_placeholders_do_not_donate_label_unit_or_range_to_other_gas(self):
        from alicat_console.config import default_config

        cfg = default_config()           # placeholders: A=CH4 500 SCCM, B=C2H4
        cfg.io_daemon = False
        win = self._window(cfg)
        try:
            win._apply_discovered_devices([
                _scan_pc("A", "He", "SLPM", 3, "COM3"),
                _scan_pc("B", "CH4", "SCCM", 2, "COM4"),
            ])
            after = {d.id: d for d in win.cfg.devices}
            self.assertFalse(after["ch4_main"].enabled,
                             "old placeholder must be disabled, not reused")
            self.assertFalse(after["c2h4_500"].enabled)
            self.assertIn("scan_a", after)
            self.assertIn("scan_b", after)
            a = after["scan_a"]
            self.assertEqual((a.gas, a.unit, a.unit_id, a.decimals),
                             ("He", "SLPM", "A", 3))
            self.assertEqual(a.label, "He A · COM3")
            self.assertEqual((a.full_scale, a.max_setpoint), (0.0, 0.0))
            self.assertIn("确认", a.notes)
            self.assertTrue(a.enabled)
            b = after["scan_b"]
            self.assertEqual((b.gas, b.unit, b.unit_id, b.decimals),
                             ("CH4", "SCCM", "B", 2))
            self.assertEqual(b.label, "CH4 B · COM4")
            self.assertEqual((b.full_scale, b.max_setpoint), (0.0, 0.0))
            ports = {p.port for p in win.cfg.ports}
            self.assertIn("COM3", ports)
            self.assertIn("COM4", ports)
        finally:
            self._close(win)

    def test_same_gas_device_keeps_its_label_role_and_confirmed_range(self):
        cfg = AppConfig(
            ports=[PortConfig(id="com3", port="COM3")],
            devices=[DeviceConfig(
                id="air_e", label="Air E bench", gas="Air", port_id="com3",
                unit_id="E", unit="SLPM", role="diluent", full_scale=250.0,
                max_setpoint=250.0, decimals=4)],
        )
        cfg.io_daemon = False
        win = self._window(cfg)
        try:
            win._apply_discovered_devices([_scan_pc("E", "Air", "SLPM", 4, "COM3")])
            after = {d.id: d for d in win.cfg.devices}
            self.assertIn("air_e", after)
            self.assertNotIn("scan_e", after)
            dev = after["air_e"]
            self.assertEqual(dev.label, "Air E bench")
            self.assertEqual(dev.role, "diluent")
            self.assertEqual(dev.full_scale, 250.0)
            self.assertEqual(dev.max_setpoint, 250.0)
            self.assertTrue(dev.enabled)
        finally:
            self._close(win)

    def test_unit_change_invalidates_the_old_range_and_relabels(self):
        cfg = AppConfig(
            ports=[PortConfig(id="com3", port="COM3")],
            devices=[DeviceConfig(
                id="air_e", label="My air meter", gas="Air", port_id="com3",
                unit_id="E", unit="SCCM", role="diluent", full_scale=500.0,
                max_setpoint=500.0, decimals=4)],
        )
        cfg.io_daemon = False
        win = self._window(cfg)
        try:
            win._apply_discovered_devices([_scan_pc("E", "Air", "SLPM", 4, "COM3")])
            dev = next(d for d in win.cfg.devices if d.id == "air_e")
            self.assertEqual(dev.unit, "SLPM")
            self.assertEqual((dev.full_scale, dev.max_setpoint), (0.0, 0.0))
            self.assertEqual(dev.label, "Air E · COM3")
            self.assertIn("确认", dev.notes)
            self.assertEqual(dev.role, "diluent")
        finally:
            self._close(win)


class DaemonProfileSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = ROOT / "runtime" / ("daemonsync-" + time.strftime("%H%M%S"))
        home.mkdir(parents=True, exist_ok=True)
        os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(home)
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)

    def _window(self, cfg):
        from alicat_console.ui.main_window import MainWindow

        win = MainWindow(cfg, demo=False)
        win.show()
        for _ in range(4):
            self.app.processEvents()
        return win

    def _fake_qapp(self):
        fake = mock.MagicMock()
        fake.platformName.return_value = "windows"
        return fake

    def test_changed_profile_flushes_and_restarts_daemon(self):
        from alicat_console.config import default_config

        cfg = default_config()
        win = self._window(cfg)
        try:
            win.cfg.devices[0].gas = "He"   # what a scan apply does to the profile
            win._persist_config()           # pending 250 ms save
            with mock.patch("alicat_console.ui.main_window.QApplication", self._fake_qapp()), \
                    mock.patch("alicat_console.ui.main_window.save_config") as save, \
                    mock.patch("alicat_console.daemon_boot.restart_daemon",
                               return_value=True) as restart, \
                    mock.patch("alicat_console.daemon_boot.ensure_daemon",
                               return_value=True) as ensure:
                win._prepare_daemon_for_connect()
            restart.assert_called_once()
            ensure.assert_not_called()
            save.assert_called_once()       # persisted before the new daemon reads it
            self.assertTrue(win.cfg.io_daemon)
        finally:
            try:
                win._force_close = True
                win.close()
                for _ in range(4):
                    self.app.processEvents()
            except Exception:
                pass

    def test_unchanged_profile_only_ensures_the_daemon(self):
        from alicat_console.config import default_config

        cfg = default_config()
        win = self._window(cfg)
        try:
            with mock.patch("alicat_console.ui.main_window.QApplication", self._fake_qapp()), \
                    mock.patch("alicat_console.daemon_boot.restart_daemon") as restart, \
                    mock.patch("alicat_console.daemon_boot.ensure_daemon",
                               return_value=True) as ensure:
                win._prepare_daemon_for_connect()
            restart.assert_not_called()
            ensure.assert_called_once()
        finally:
            try:
                win._force_close = True
                win.close()
                for _ in range(4):
                    self.app.processEvents()
            except Exception:
                pass

    def test_failed_restart_falls_back_to_direct_serial(self):
        from alicat_console.config import default_config

        cfg = default_config()
        win = self._window(cfg)
        try:
            win.cfg.devices[0].gas = "He"
            with mock.patch("alicat_console.ui.main_window.QApplication", self._fake_qapp()), \
                    mock.patch("alicat_console.ui.main_window.save_config"), \
                    mock.patch("alicat_console.daemon_boot.restart_daemon",
                               return_value=False):
                win._prepare_daemon_for_connect()
            self.assertFalse(win.cfg.io_daemon)
            self.assertIsNone(win._daemon_config_fp)
        finally:
            try:
                win._force_close = True
                win.close()
                for _ in range(4):
                    self.app.processEvents()
            except Exception:
                pass


class DiscoveryUnitFallbackTests(unittest.TestCase):
    def test_old_firmware_unit_comes_from_data_table_when_ls_is_missing(self):
        from alicat_console import discovery

        class Transport:
            def transact_lines(self, command, **kwargs):
                return ["A D05  Mass        signed   +00.000 +02.000    SLPM "]

        self.assertEqual(discovery._data_table_unit(Transport(), "A"), "SLPM")

    def test_no_table_gives_empty_unit(self):
        from alicat_console import discovery

        class Transport:
            def transact_lines(self, command, **kwargs):
                raise OSError("no answer")

        self.assertEqual(discovery._data_table_unit(Transport(), "A"), "")


class DaemonProbeToleranceTests(unittest.TestCase):
    def test_liveness_probe_does_not_trigger_safe_stop(self):
        """Opening/closing a TCP probe on the RPC port is not a lost client."""
        import socket
        from alicat_console.config import default_config
        from alicat_console.daemon import IoDaemon
        from alicat_console.daemon_client import DaemonEngine
        from alicat_console.simulator import SimulatorBus

        cfg = default_config()
        daemon = IoDaemon(cfg, SimulatorBus(cfg.devices), port=0,
                          client_timeout_s=30.0, poll_interval_s=0.05)
        daemon.start()
        self.addCleanup(daemon.stop)
        engine = DaemonEngine(port=daemon.rpc_port)
        self.addCleanup(engine.close)
        result = engine.connect()
        self.assertTrue(getattr(result, "connected", True))
        engine.poll_all()
        # What the footer does every couple of seconds: TCP connect, close.
        socket.create_connection(("127.0.0.1", daemon.rpc_port), timeout=2.0).close()
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            engine.poll_all()
            time.sleep(0.05)
        self.assertFalse(daemon._safe_stopped,
                         "a liveness probe must not look like a lost client")
        self.assertTrue(daemon._rpc_conns)


if __name__ == "__main__":
    unittest.main()
