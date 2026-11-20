
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\tree_card.py')
t = p.read_text(encoding='utf-8')
t = t.replace('win = MainWindow(CFG, demo=True)', 'win = MainWindow(CFG, demo=False)', 1)
p.write_text(t, encoding='utf-8')
print('tree probe uses the real config')
