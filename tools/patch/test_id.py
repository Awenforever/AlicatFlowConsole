
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_device_cards.py')
t = p.read_text(encoding='utf-8')

old = '''        board = self.win.card_board
        # The cards appear once the demo worker has pushed a snapshot; wait for
        # the one this test drags instead of assuming it is already there.
        for _ in range(80):
            if "ch4_main" in board.cards:
                break
            APP.processEvents()
        self.assertIn("ch4_main", board.cards)
        card = board.cards["ch4_main"]'''
assert old in t, 'lookup anchor'
new = '''        board = self.win.card_board
        # Card ids come from the configuration that happens to be on this
        # machine (rig serials, demo names, ...), so take whatever the board
        # actually holds instead of a hard-coded id.
        for _ in range(80):
            if len(board._order) >= 2:
                break
            APP.processEvents()
        self.assertGreaterEqual(len(board._order), 2)
        first_id = board._order[0]
        card = board.cards[first_id]'''
t = t.replace(old, new, 1)

old2 = '''        start = board._order.index("ch4_main")'''
assert old2 in t, 'index anchor'
t = t.replace(old2, '        start = board._order.index(first_id)', 1)
p.write_text(t, encoding='utf-8')
print('test uses the board order, not a fixed id')
