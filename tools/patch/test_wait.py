
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_device_cards.py')
t = p.read_text(encoding='utf-8')

old = '''        board = self.win.card_board
        # win.cards can still point at the board that was current when the
        # window was built; the board it just switched to owns the live cards.
        card = self.win.card_board.cards["ch4_main"]'''
assert old in t, 'lookup anchor'
new = '''        board = self.win.card_board
        # The cards appear once the demo worker has pushed a snapshot; wait for
        # the one this test drags instead of assuming it is already there.
        for _ in range(80):
            if "ch4_main" in board.cards:
                break
            APP.processEvents()
        self.assertIn("ch4_main", board.cards)
        card = board.cards["ch4_main"]'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('test waits for its card')
