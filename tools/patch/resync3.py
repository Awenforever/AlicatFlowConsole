
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\transport.py')
t = p.read_text(encoding='utf-8')
old = '''        self.last_error = ""'''
assert old in t, 'init anchor'
new = '''        self.last_error = ""
        # Frames that arrived with junk bytes before the unit letter.
        self.stray_bytes = 0'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('counter added')
