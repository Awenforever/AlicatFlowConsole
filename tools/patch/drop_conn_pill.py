
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old_alias = '        self.conn_pill = self.status_strip.conn_pill\n'
assert old_alias in t, 'alias'
t = t.replace(old_alias, '', 1)

old_update = '''        self.conn_pill.setText(text)
        self.conn_pill.setToolTip(tip)
        self.conn_pill.setStyleSheet(f"font-size:11px; color:{color}; padding:0 2px;")
'''
assert old_update in t, 'update'
t = t.replace(old_update, '', 1)
p.write_text(t, encoding='utf-8')
print('connection pill removed from the window')
