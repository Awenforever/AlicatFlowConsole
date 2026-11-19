from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


# design constants next to the board
sub('''class CardBoard(QWidget):
    """List stack or 2-column grid, both drag-reorderable."""''',
    '''class CardBoard(QWidget):
    """List stack or grid, both drag-reorderable.

    A grid tile is a fixed design (300 x 222) that the board keeps at roughly
    that size: widening the panel adds columns instead of inflating the tile.
    That is what keeps a wide window visually identical to a narrow one.
    """

    DESIGN_W = 300.0
    DESIGN_H = 222.0
    GRID_GAP = 8''')

sub('''    def _columns(self) -> int:
        if self.mode != "grid":
            return 1
        # A wider panel gets more columns instead of one huge card: the dial
        # only scales well while the cell stays near its design width.
        if self.width() >= 940:
            return 3
        return 2 if self.width() >= 440 else 1''',
    '''    def _columns(self) -> int:
        if self.mode != "grid":
            return 1
        # Enough columns to keep every cell near the 300 px design width.
        usable = max(1.0, self.width() - 2.0 * self.GRID_GAP)
        fitting = int(round(usable / (self.DESIGN_W + self.GRID_GAP)))
        return max(1, min(6, fitting))''')

sub('''    def _sync_grid_heights(self, cols: int) -> None:
        """Let grid cards grow with the panel instead of only widening."""
        spacing = 8
        cell = (self.width() - (cols - 1) * spacing) / max(1, cols)
        height = int(max(172, min(288, cell * 0.74)) if cell <= 300
                   else max(172, round(222 * cell / 300.0)))
        # One scale for the whole board, derived from the cell width, so the
        # dial, numerals, icons and spacing grow together.
        scale = max(0.90, min(1.18, cell / 300.0))''',
    '''    def _sync_grid_heights(self, cols: int) -> None:
        """Keep every tile at the design aspect ratio, at the cell's scale."""
        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        # One scale for the whole board; the height follows it, so the tile is
        # always the same picture, just bigger or smaller.
        scale = max(0.80, min(1.60, cell / self.DESIGN_W))
        height = int(round(self.DESIGN_H * scale))''')

p.write_text(t, encoding='utf-8')
print('grid size model rewritten')