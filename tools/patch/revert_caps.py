
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        right_panel.setMinimumWidth(480)
        # Cap the device panel: past ~620 px a grid tile is better served by a
        # second column than by stretching, and a full-screen window must not
        # turn one card into a poster.
        right_panel.setMaximumWidth(640)
        self.right_panel = right_panel''',
    '''        right_panel.setMinimumWidth(480)''')

sub('''        # Never let one tile grow past the width it was designed to reach: more
        # panel width should buy more columns, not a bigger card.
        cell = min(cell, self.GRID_CARD_MAX)
''', '''''')
p.write_text(t, encoding='utf-8')
print('panel and cell caps reverted')
