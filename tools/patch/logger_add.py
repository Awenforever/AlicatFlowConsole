
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\app.py')
t = p.read_text(encoding='utf-8')
old = '''import logging'''
assert old in t, 'import anchor'
new = '''import logging

logger = logging.getLogger("alicat_console.app")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('module logger added')
