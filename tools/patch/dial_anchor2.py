
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        self.grid_range.setGeometry(rect.x(), top + mini_h + 1, width, range_h)'''
assert old in t
new = '''        # The dial only paints to ~0.83 of its widget height (measured on the
        # rendered pixels), so hanging the label off the widget bottom left a
        # visible gap of about ten pixels.
        painted = int(round(0.83 * mini_h))
        self.grid_range.setGeometry(rect.x(), top + painted + 1, width, range_h)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('label hung on the painted edge')
