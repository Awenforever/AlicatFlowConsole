
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_device_cards.py')
t = p.read_text(encoding='utf-8')
old = '''        cls.win.show()
        APP.processEvents()'''
assert old in t, 'setup anchor'
new = '''        cls.win.show()
        APP.processEvents()
        # The window minimum is now wide enough for the grid, so the panel may
        # open in grid mode; this class is about the list row's drag, so ask
        # for the list explicitly instead of inheriting whatever wins the
        # width rule.
        cls.win._set_view_mode("list", persist=False)
        APP.processEvents()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('test pins the list view')
