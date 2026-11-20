
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\persist_probe.py')
t = p.read_text(encoding='utf-8')
old = '''HOME = Path(r"C:\\\\Users\\\\king_\\\\AppData\\\\Local\\\\Temp\\\\alicat-persist-" + time.strftime("%H%M%S"))'''
assert old in t, 'home anchor'
new = '''ROOT_DIR = Path(r"E:\\\\__VIVE__\\\\Documents\\\\deepseek-harness\\\\default-workspace\\\\alicat-flow-console")
HOME = ROOT_DIR / "runtime" / ("persist-home-" + time.strftime("%H%M%S"))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe home moved into the workspace')
