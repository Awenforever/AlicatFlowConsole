
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)'''
assert old in t, 'size policy anchor'
new = '''        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        # A grid tile is never drawn smaller than the approved baseline, so the
        # panel itself has a floor: two design-width tiles plus the gap.
        if self.mode == "grid":
            self.setMinimumWidth(int(self.grid_min_width()))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('grid panel floor installed')
