
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '        lead.setFixedWidth(30)'
assert old in t
new = ('        # 13 px + the 10 px margin puts the first button at x=16, exactly on\n'
       '        # the left panel border (the central layout margin).\n'
       '        lead.setFixedWidth(13)')
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('toolbar lead shortened to align with the panel')
