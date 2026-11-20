
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_titlebar.py')
t = p.read_text(encoding='utf-8')
old = '''    def test_escape_hatch_keeps_the_native_caption(self):'''
assert old in t
new = '''    def test_maximize_toggle_changes_window_state(self):
        window = self._window()
        self.assertFalse(window.isMaximized())
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertTrue(window.isMaximized())
        window._toggle_maximized()
        for _ in range(4):
            self.app.processEvents()
        self.assertFalse(window.isMaximized())
        window._force_close = True
        window.close()

    def test_escape_hatch_keeps_the_native_caption(self):'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('maximize test added')
