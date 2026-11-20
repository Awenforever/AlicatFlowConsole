
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\cmp_tree.py')
t = p.read_text(encoding='utf-8')
t = t.replace('win.resize(1300, 720)', 'win.resize(int(sys.argv[3]) if len(sys.argv) > 3 else 1300, 720)', 1)
p.write_text(t, encoding='utf-8')
print('cmp_tree takes a width')
