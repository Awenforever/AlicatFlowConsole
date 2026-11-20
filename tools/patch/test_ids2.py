
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_device_cards.py')
t = p.read_text(encoding='utf-8')
for old, new in (
    ('        self.assertEqual(board._pending_drag_id, "ch4_main")',
     '        self.assertEqual(board._pending_drag_id, first_id)'),
    ('        self.assertEqual(board._dragging_id, "ch4_main")',
     '        self.assertEqual(board._dragging_id, first_id)'),
    ('        self.assertNotEqual(board._order.index("ch4_main"), start)',
     '        self.assertNotEqual(board._order.index(first_id), start)'),
    ('        # card relative to wherever ch4_main currently sits.',
     '        # card relative to wherever the first card currently sits.'),
):
    assert old in t, old[:40]
    t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('all hard-coded ids replaced')
