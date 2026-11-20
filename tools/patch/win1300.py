
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\real_window.py')
t = p.read_text(encoding='utf-8')
t = t.replace('win.resize(1120, 700)', 'win.resize(1300, 720)', 1)
p.write_text(t, encoding='utf-8')
print('window probe at the floor size')
