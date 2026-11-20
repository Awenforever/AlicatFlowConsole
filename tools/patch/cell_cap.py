
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        width = int(round(cell))
        scale = max(0.85, min(1.6, cell / self.DESIGN_W))'''
assert old in t, 'cell anchor'
new = '''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        # Never let one tile grow past the width it was designed to reach: more
        # panel width should buy more columns, not a bigger card.
        cell = min(cell, self.GRID_CARD_MAX)
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        width = int(round(cell))
        scale = max(0.85, min(1.6, cell / self.DESIGN_W))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('cards capped at the design maximum width')
