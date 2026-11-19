from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# ---- 1. card board: fixed two columns, clamped card width ----
sub('''    DESIGN_W = 300.0
    DESIGN_H = 222.0
    GRID_GAP = 8''',
    '''    DESIGN_W = 300.0
    DESIGN_H = 222.0
    GRID_GAP = 8
    GRID_COLS = 2
    GRID_CARD_MIN = 240.0
    GRID_CARD_MAX = 392.0
    # The same width at which a list row stops being comfortable: grid cannot
    # grow past CARD_MAX and list cannot shrink below this, so the two rules
    # meet at one threshold instead of fighting each other.
    @classmethod
    def switch_width(cls) -> float:
        return cls.GRID_COLS * cls.GRID_CARD_MAX + (cls.GRID_COLS - 1) * cls.GRID_GAP

    @classmethod
    def grid_min_width(cls) -> float:
        return cls.GRID_COLS * cls.GRID_CARD_MIN + (cls.GRID_COLS - 1) * cls.GRID_GAP''')

sub('''    def _columns(self) -> int:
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
        return 2 if width >= 440 else 1''',
    '''    def _columns(self) -> int:
        # Two columns, always: the tile grows until it hits its maximum, and
        # the panel switches to the list before the tile would have to stop.
        return self.GRID_COLS if self.mode == "grid" else 1''')

sub('''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        # The tile keeps the design aspect ratio at every width, and the
        # content scale is the cell's own ratio: same picture, other size.
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        scale = max(0.80, min(1.60, cell / self.DESIGN_W))''',
    '''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        cell = max(self.GRID_CARD_MIN, min(self.GRID_CARD_MAX, cell))
        # The tile keeps the design aspect ratio at every width, and the
        # content scale is the cell's own ratio: same picture, other size.
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        scale = cell / self.DESIGN_W''')

p.write_text(t, encoding='utf-8')
print('layout policy installed')