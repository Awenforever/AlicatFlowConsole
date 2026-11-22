
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        width = self._panel_width()
        if width <= 0:
            return'''
assert old in t
new = '''        width = self._panel_width()
        # Before the first layout the panel reports a near-zero width, and the
        # width rule then "corrects" a saved list view to grid at startup.
        if width < 200:
            return'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('early width guard added')
