
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 1. the tile never drops below the design: scale follows the raw cell only
#    when the cell is big enough, otherwise the window minimum should have
#    prevented it.
sub('''        cell = max(self.GRID_CARD_MIN, min(self.GRID_CARD_MAX, cell))''',
    '''        cell = max(self.GRID_CARD_MIN, min(self.GRID_CARD_MAX, cell))   # noqa: E501''')

# 2. the window floor: left column + two design tiles + gaps + margins
sub('''        self.setMinimumSize(1120, 700)''',
    '''        # The device column must be able to hold two 300 px tiles plus the
        # gap, otherwise a grid card is squeezed narrower than its design and
        # the content is clipped.  1300 keeps that true at the default 52/48
        # split with room for the left column.
        self.setMinimumSize(1300, 720)''')

p.write_text(t, encoding='utf-8')
print('window floor raised to 1300x720')
