
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        if self.is_grid:
            self.setMinimumWidth(206)
            self.setMaximumWidth(460)'''
assert old in t, 'max width anchor'
new = '''        if self.is_grid:
            self.setMinimumWidth(206)
            # No upper bound: the grid is two fixed columns, so a wide panel
            # must widen the tiles.  Capping them at 460 was why a 1492 px
            # board showed two 460 px cards and 570 px of nothing.
            self.setMaximumWidth(16777215)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('card width cap removed')
