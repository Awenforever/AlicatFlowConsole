from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_titlebar.py'
t = p.read_text(encoding='utf-8')
old = '''    def test_maximize_toggle_changes_window_state(self):
        window = self._window()
        self.assertFalse(window.isMaximized())
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertTrue(window.isMaximized())
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertFalse(window.isMaximized())'''
new = '''    def test_maximize_toggle_uses_the_work_area(self):
        window = self._window()
        before = window.geometry()
        self.assertFalse(getattr(window, "_custom_max", False))
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertTrue(getattr(window, "_custom_max", False))
        screen = window.screen()
        if screen is not None:
            # A shell dock may reserve part of the screen; the window must
            # match the available geometry, not the raw screen.
            self.assertEqual(window.geometry(), screen.availableGeometry())
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertFalse(getattr(window, "_custom_max", False))
        self.assertEqual(window.geometry(), before)'''
assert old in t
p.write_text(t.replace(old, new, 1), encoding='utf-8')
print('maximize test updated')