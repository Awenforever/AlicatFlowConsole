
import re
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


# 1. the grid policy: two columns, tile 300..460, list above
sub('''class CardBoard(QWidget):
    """List stack or 2-column grid, both drag-reorderable."""''',
    '''class CardBoard(QWidget):
    """List stack or grid, both drag-reorderable.

    The grid is always two columns; the tile grows from the 300 px design to
    its maximum, and past that the panel switches to the list instead of
    leaving a wide empty cell.
    """

    DESIGN_W = 300.0
    DESIGN_H = 222.0
    GRID_GAP = 8
    GRID_COLS = 2
    GRID_CARD_MIN = 300.0
    GRID_CARD_MAX = 460.0

    @classmethod
    def switch_width(cls) -> float:
        return cls.GRID_COLS * cls.GRID_CARD_MAX + (cls.GRID_COLS - 1) * cls.GRID_GAP

    @classmethod
    def grid_min_width(cls) -> float:
        return cls.GRID_COLS * cls.GRID_CARD_MIN + (cls.GRID_COLS - 1) * cls.GRID_GAP''')

sub('''    def _columns(self) -> int:
        if self.mode != "grid":
            return 1
        # A wider panel gets more columns instead of one huge card: the dial
        # only scales well while the cell stays near its design width.
        if self.width() >= 940:
            return 3
        return 2 if self.width() >= 440 else 1''',
    '''    def _columns(self) -> int:
        return self.GRID_COLS if self.mode == "grid" else 1''')

sub('''        spacing = 8
        cell = (self.width() - (cols - 1) * spacing) / max(1, cols)
        height = int(max(172, min(288, cell * 0.74)) if cell <= 300
                   else max(172, round(222 * cell / 300.0)))
        # One scale for the whole board, derived from the cell width, so the
        # dial, numerals, icons and spacing grow together.
        scale = max(0.90, min(1.18, cell / 300.0))''',
    '''        gap = self.GRID_GAP
        cell = (self.width() - (cols - 1) * gap) / max(1, cols)
        cell = max(self.GRID_CARD_MIN, min(self.GRID_CARD_MAX, cell))
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        scale = cell / self.DESIGN_W''')

# 2. auto view switching follows the card maximum
sub('''    LIST_AUTO_WIDTH = 610
    GRID_AUTO_WIDTH = 510''',
    '''    LIST_AUTO_WIDTH = int(CardBoard.switch_width())
    GRID_AUTO_WIDTH = LIST_AUTO_WIDTH - 20''')

# 3. font sizes: the baseline literal at 1.0, an integer above it
anchor = '''    def set_ui_scale(self, scale: float) -> None:'''
sub(anchor, '''    @staticmethod
    def _fs(design: float, s: float) -> str:
        """Stylesheet font size: the baseline literal at 1.0, integer above."""
        if abs(s - 1.0) < 0.001:
            return f"{design:g}"
        return str(max(1, int(round(design * s))))

''' + anchor)

pattern = re.compile(r"round\(([0-9.]+) \* s, 1\)")
count = len(pattern.findall(t))
t = pattern.sub(lambda m: f"self._fs({m.group(1)}, s)", t)

# 4. reach the tile ratio, and nudge content so integer rounding cannot thin it
sub('''        scale = max(0.86, min(1.45, float(scale)))''',
    '''        scale = max(0.80, min(1.70, float(scale)))
        if scale > 1.05:
            scale = min(1.72, scale * 1.06)''')

# 5. the pressure pair joined the scaling path late
sub('''        if getattr(self, "temp_label", None) is not None:''',
    '''        if getattr(self, "pressure_label", None) is not None:
            self.pressure_label.setStyleSheet(
                f"font-size:{self._fs(9.5, s)}px; color:#667085;")
        if getattr(self, "pressure_sign", None) is not None:
            self.pressure_sign.setFixedWidth(int(round(5 * s)))
            self.pressure_sign.setStyleSheet(
                f"font-size:{self._fs(9.5, s)}px; color:#667085;")
        if getattr(self, "temp_label", None) is not None:''')

p.write_text(t, encoding='utf-8')
print('policy + fonts + compensation applied, structure untouched')
