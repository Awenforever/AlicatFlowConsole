"""Diagnostics rules: findings, severity order and port repair proposals."""
import os
import unittest

from alicat_console.config import default_config
from alicat_console.diagnostics import (
    SEVERITY_ERROR, SEVERITY_INFO, SEVERITY_WARN, analyze, propose_port_fix,
)
from alicat_console.models import DeviceSnapshot, PortConfig


def _snap(device_id: str, unit_id: str, online: bool = True, **kwargs) -> DeviceSnapshot:
    snap = DeviceSnapshot(device_id=device_id, unit_id=unit_id)
    snap.online = online
    for key, value in kwargs.items():
        setattr(snap, key, value)
    return snap


USB_PORTS = [
    {"device": "COM3", "description": "USB Serial Port", "vid": 0x0403,
     "pid": 0x6001, "serial_number": "A1"},
    {"device": "COM7", "description": "USB Serial Port", "vid": 0x0403,
     "pid": 0x6001, "serial_number": "B2"},
]


class PortRepairTests(unittest.TestCase):
    def test_a_present_port_needs_no_fix(self):
        cfg = default_config()
        cfg.ports[0].port = "COM3"
        self.assertIsNone(propose_port_fix(cfg.ports[0], USB_PORTS, set()))

    def test_a_unique_match_is_offered_automatically(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].vid = "0403"
        cfg.ports[0].pid = "6001"
        cfg.ports[0].serial_number = "B2"
        fix = propose_port_fix(cfg.ports[0], USB_PORTS, set())
        self.assertEqual(fix.new_port, "COM7")
        self.assertTrue(fix.actionable)

    def test_several_matches_become_a_choice(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].vid = "0403"
        cfg.ports[0].pid = "6001"
        fix = propose_port_fix(cfg.ports[0], USB_PORTS, set())
        self.assertEqual(fix.new_port, "")
        self.assertEqual(sorted(fix.candidates), ["COM3", "COM7"])
        self.assertFalse(fix.actionable)

    def test_a_port_claimed_by_another_group_is_not_proposed(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].vid = "0403"
        cfg.ports[0].pid = "6001"
        fix = propose_port_fix(cfg.ports[0], USB_PORTS, {"COM3", "COM7"})
        self.assertEqual(fix.candidates, [])

    def test_an_empty_port_is_left_to_automatic_matching(self):
        cfg = default_config()
        cfg.ports[0].port = ""
        self.assertIsNone(propose_port_fix(cfg.ports[0], USB_PORTS, set()))


class AnalyzeTests(unittest.TestCase):
    def _bound(self):
        cfg = default_config()
        cfg.excel.path = "d:/work/工况.xlsx"
        for index, mapping in enumerate(cfg.excel.mappings):
            mapping.column = chr(ord("H") + index)
        return cfg

    def test_a_clean_setup_has_no_errors(self):
        cfg = self._bound()
        snaps = [_snap(d.id, d.unit_id, latency_ms=40) for d in cfg.devices]
        findings = analyze(cfg, snaps, USB_PORTS, connected=True)
        self.assertEqual([f for f in findings if f.severity == SEVERITY_ERROR], [])

    def test_errors_are_reported_before_warnings(self):
        cfg = self._bound()
        snaps = [
            _snap(cfg.devices[0].id, cfg.devices[0].unit_id, True,
                  latency_ms=40, retry_count=2),
            _snap(cfg.devices[1].id, cfg.devices[1].unit_id, False),
        ]
        findings = analyze(cfg, snaps, USB_PORTS, connected=True)
        severities = [f.severity for f in findings]
        self.assertEqual(severities[0], SEVERITY_ERROR)
        self.assertLess(severities.index(SEVERITY_ERROR),
                        severities.index(SEVERITY_WARN))
        self.assertTrue(any("离线" in f.title for f in findings))

    def test_a_gas_mismatch_points_at_the_device(self):
        cfg = self._bound()
        device = cfg.devices[0]
        snaps = [_snap(device.id, device.unit_id, True, gas="N2")]
        findings = analyze(cfg, snaps, USB_PORTS, connected=True)
        mismatch = [f for f in findings if "气体不一致" in f.title]
        self.assertEqual(len(mismatch), 1)
        self.assertEqual(mismatch[0].fix, "open_device")
        self.assertEqual(mismatch[0].data["device_id"], device.id)

    def test_unbound_devices_are_listed(self):
        cfg = default_config()
        cfg.excel.path = "d:/work/工况.xlsx"
        findings = analyze(cfg, [], USB_PORTS, connected=False)
        unbound = [f for f in findings if "没有选择来源列" in f.title]
        self.assertEqual(len(unbound), 1)
        self.assertEqual(unbound[0].fix, "open_settings")

    def test_a_stale_com_port_offers_repair(self):
        cfg = self._bound()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].vid = "0403"
        cfg.ports[0].pid = "6001"
        findings = analyze(cfg, [], USB_PORTS, connected=False)
        port_issue = [f for f in findings if "端口不存在" in f.title]
        self.assertEqual(len(port_issue), 1)
        self.assertIn(port_issue[0].fix, ("port", "port_options"))

    def test_missing_excel_is_only_a_hint(self):
        cfg = default_config()
        findings = analyze(cfg, [], USB_PORTS, connected=False)
        hint = [f for f in findings if "Excel" in f.title]
        self.assertEqual(hint[0].severity, SEVERITY_INFO)

    def test_duplicate_unit_ids_are_an_error(self):
        cfg = self._bound()
        cfg.excel.path = "d:/work/工况.xlsx"
        cfg.devices[1].port_id = cfg.devices[0].port_id
        cfg.devices[1].unit_id = cfg.devices[0].unit_id
        findings = analyze(cfg, [], USB_PORTS, connected=False)
        self.assertTrue(any("重复" in f.title for f in findings))


class PortInfoHelperTests(unittest.TestCase):
    def test_integer_and_string_vids_compare_equal(self):
        from alicat_console.diagnostics import _same_hex
        self.assertTrue(_same_hex("403", 0x0403))
        self.assertTrue(_same_hex("0403", "0x0403"))
        self.assertFalse(_same_hex(None, 0x0403))


class EmptyEnumerationTests(unittest.TestCase):
    def test_a_configured_com_is_reported_when_no_port_exists(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        findings = analyze(cfg, [], [], connected=False)
        self.assertTrue(any("端口不存在" in f.title for f in findings))

    def test_an_unknown_enumeration_is_not_reported_as_missing(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        findings = analyze(cfg, [], None, connected=False)
        self.assertFalse(any("端口不存在" in f.title for f in findings))

    def test_a_claimed_match_is_not_replaced_by_a_free_port(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].vid = "0403"
        cfg.ports[0].pid = "6001"
        cfg.ports[0].serial_number = "B2"
        cfg.ports.append(PortConfig(id="bus2", port="COM7"))
        findings = analyze(cfg, [], USB_PORTS, connected=False)
        port_issue = [f for f in findings if "端口不存在" in f.title]
        self.assertEqual(len(port_issue), 1)
        self.assertEqual(port_issue[0].data["port_fix"].candidates, [])
        self.assertIn("占用", port_issue[0].detail)


@unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM"), "needs a Qt platform")
class RepairButtonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _dialog(self, cfg, ports, picked=None):
        import alicat_console.ui.diagnostics_dialog as module
        self._saved = module.list_serial_port_info
        module.list_serial_port_info = lambda: ports
        self.calls = {"saved": 0, "restart": 0}
        dialog = module.DiagnosticsDialog(
            cfg, lambda: [], None, None,
            on_restart=lambda: self.calls.__setitem__(
                "restart", self.calls["restart"] + 1),
            on_save_config=lambda: self.calls.__setitem__(
                "saved", self.calls["saved"] + 1))
        self.addCleanup(self._restore)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def _restore(self):
        import alicat_console.ui.diagnostics_dialog as module
        module.list_serial_port_info = self._saved

    def _click_named(self, dialog, label):
        from PySide6.QtWidgets import QPushButton
        for button in dialog.findChildren(QPushButton):
            if button.text() == label:
                button.click()
                return True
        return False

    def test_the_choice_button_actually_applies_the_port(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].vid = "0403"
        cfg.ports[0].pid = "6001"
        dialog = self._dialog(cfg, USB_PORTS)
        dialog.show()
        self.app.processEvents()
        self.assertTrue(self._click_named(dialog, "改用"))
        self.app.processEvents()
        self.assertIn(cfg.ports[0].port, ("COM3", "COM7"))
        self.assertEqual(self.calls["saved"], 1)
        self.assertEqual(self.calls["restart"], 1)

    def test_a_unique_match_is_repaired_with_one_click(self):
        cfg = default_config()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].vid = "0403"
        cfg.ports[0].pid = "6001"
        cfg.ports[0].serial_number = "A1"
        dialog = self._dialog(cfg, USB_PORTS)
        dialog.show()
        self.app.processEvents()
        dialog.auto_repair()
        self.app.processEvents()
        self.assertEqual(cfg.ports[0].port, "COM3")
        self.assertEqual(self.calls["saved"], 1)
        self.assertEqual(self.calls["restart"], 1)

    def test_the_window_reports_read_only_mode(self):
        cfg = default_config()
        import alicat_console.ui.diagnostics_dialog as module
        dialog = module.DiagnosticsDialog(cfg, lambda: [], None, None,
                                          read_only=True)
        self.addCleanup(dialog.deleteLater)
        self.assertTrue(any("只读" in f.title for f in dialog._findings))

if __name__ == "__main__":
    unittest.main()