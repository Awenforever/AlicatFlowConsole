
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
