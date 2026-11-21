
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_card_scaling.py')
t = p.read_text(encoding='utf-8')
old = '''        height = int(round(width * 222 / 300))
        card.setFixedSize(width, height)'''
assert old in t, 'ink size anchor'
new = '''        height = int(round(width * 222 / 300))
        card.setFixedWidth(width)
        # setFixedSize alone is overridden by the card's own grid height: the
        # board drives both numbers in the app, so the test must too.
        card.set_grid_height(height)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('ink test sizes the card the way the board does')
