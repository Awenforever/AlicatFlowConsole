
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = 'toolbar.layout().setContentsMargins(10, 4, 10, 4)'
assert old in t
new = ('# Measured on the rig: the panel border sits at x=20, so the toolbar\n'
       '        # margin plus its lead spacer must add up to the same column.\n'
       '        toolbar.layout().setContentsMargins(4, 4, 10, 4)')
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('toolbar margin tuned to the measured border')
