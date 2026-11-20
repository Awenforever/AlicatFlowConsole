
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        if self.mode != "grid":
            return 1
        width = max(1, self.width())
        ideal = int(round(width / 360.0))
        return max(1, min(4, ideal))'''
assert old in t, 'columns anchor'
new = '''        if self.mode != "grid":
            return 1
        width = self.width()
        if width <= 1:
            # Before the first real layout pass the board reports 0; assuming
            # "one column" there used to stick and leave one enormous tile.
            return self.GRID_COLS
        ideal = int(round(width / 360.0))
        return max(1, min(4, ideal))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('zero-width column guess fixed')
