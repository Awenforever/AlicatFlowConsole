
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)'
assert old in t, 'size policy anchor'
new = '''        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        # A grid tile must never be drawn narrower than the approved design:
        # two 300 px tiles plus the gap is the panel's floor.
        if self.mode == "grid":
            self.setMinimumWidth(int(self.grid_min_width()))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('floor added')
