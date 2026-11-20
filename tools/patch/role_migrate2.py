
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''        self.cfg = cfg
        self._infer_missing_roles()
        self.setWindowIcon(alicat_mark_icon(64))
        self.demo = demo'''
assert old in t, 'init anchor'
new = '''        self.cfg = cfg
        self.setWindowIcon(alicat_mark_icon(64))
        self.demo = demo'''
t = t.replace(old, new, 1)

old2 = '''        self.read_only = read_only'''
assert old2 in t, 'readonly anchor'
new2 = '''        self.read_only = read_only
        # Roles are filled in only once the window knows whether it is a demo
        # (the migration persists the config, and that check needs self.demo).
        self._infer_missing_roles()'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('migration moved after demo is known')
