
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_device_cards.py')
t = p.read_text(encoding='utf-8')
old = '''        card = self.win.cards["ch4_main"]'''
assert old in t
new = '''        # win.cards can still point at the board that was current when the
        # window was built; the board it just switched to owns the live cards.
        card = self.win.card_board.cards["ch4_main"]'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('test reads the live board')
