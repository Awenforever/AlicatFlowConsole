
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old = '''        s = getattr(self, "_ui_scale", 1.0)
        gap = max(2, int(round(3 * s)))
        range_h = max(12, int(round(15 * s)))'''
assert old in t, 'gap block'
new = '''        s = getattr(self, "_ui_scale", 1.0)
        # A scaled dial paints its needle and arc right up to the widget edge,
        # so the full-scale label needs a real gap above it, not a hairline.
        gap = max(6, int(round(9 * s)))
        range_h = max(12, int(round(16 * s)))'''
t = t.replace(old, new, 1)

old2 = '''        self.grid_range.raise_()
        self.mini.raise_()'''
assert old2 in t, 'raise block'
new2 = '''        # The label goes on top: raising the dial last let its needle draw
        # across "500 sccm" whenever the two bands met.
        self.mini.raise_()
        self.grid_range.raise_()'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('mini dial lifted above the full-scale label')
