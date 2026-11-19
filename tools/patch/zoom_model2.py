from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


sub('''    def _columns(self) -> int:
        if self.mode != "grid":
            return 1
        # Enough columns to keep every cell near the 300 px design width.
        usable = max(1.0, self.width() - 2.0 * self.GRID_GAP)
        fitting = int(round(usable / (self.DESIGN_W + self.GRID_GAP)))
        return max(1, min(6, fitting))''',
    '''    def _columns(self) -> int:
        if self.mode != "grid":
            return 1
        # Keep the cell near the design width: 2 columns as soon as there is
        # room, then one more for every ~640 px, so a wide panel shows more
        # tiles instead of inflating two of them.
        width = self.width()
        if width >= 2000:
            return 5
        if width >= 1500:
            return 4
        if width >= 940:
            return 3
        return 2 if width >= 440 else 1''')

sub('''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        # One scale for the whole board; the height follows it, so the tile is
        # always the same picture, just bigger or smaller.
        scale = max(0.80, min(1.60, cell / self.DESIGN_W))
        height = int(round(self.DESIGN_H * scale))''',
    '''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        # The tile keeps the design aspect ratio at every width, and the
        # content scale is the cell's own ratio: same picture, other size.
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        scale = max(0.80, min(1.60, cell / self.DESIGN_W))''')

p.write_text(t, encoding='utf-8')
print('columns and heights set to the design aspect')