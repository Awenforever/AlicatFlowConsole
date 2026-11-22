from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_titlebar.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def test_maximize_toggle_uses_the_work_area(self):')
end = t.index('    def test_maximize_to_work_area_matches_available_geometry(self):')
new = '''    def test_maximize_toggle_uses_the_native_maximised_state(self):
        window = self._window()
        window.show()
        self.app.processEvents()
        window._toggle_maximized()
        for _ in range(6):
            self.app.processEvents()
        self.assertTrue(window.isMaximized())
        screen = window.screen()
        if screen is not None:
            self.assertEqual(window.width(), screen.availableGeometry().width())
            self.assertGreaterEqual(window.geometry().top(), 0)
        window._toggle_maximized()
        for _ in range(6):
            self.app.processEvents()
        self.assertFalse(window.isMaximized())

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('titlebar test updated')