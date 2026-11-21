
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''            "cards": {d.unit_id: (c.x(), c.y(), c.width(), c.height())'''
assert old in t, 'cards anchor'
new = '''            "card_limits": {c.device.unit_id: (c.minimumWidth(),
                                               c.maximumWidth(),
                                               c.width(), c.height())
                            for c in board.cards.values()},
            "cards": {d.unit_id: (c.x(), c.y(), c.width(), c.height())'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('card limits dumped')
