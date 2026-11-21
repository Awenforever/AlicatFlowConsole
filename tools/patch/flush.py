
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '            toolbar.layout().setContentsMargins(4, 4, 10, 4)'
assert old in t
t = t.replace(old, '            toolbar.layout().setContentsMargins(0, 4, 10, 4)', 1)
old2 = '        lead.setFixedWidth(3)'
assert old2 in t
t = t.replace(old2, '        lead.setFixedWidth(0)', 1)
p.write_text(t, encoding='utf-8')
print('toolbar flush with the panel border')
