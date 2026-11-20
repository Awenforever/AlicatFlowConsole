
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\floor_pair.py')
t = p.read_text(encoding='utf-8')
t = t.replace('a = QImage(str(ROOT / "floor-card.png"))', 'a = QImage(str(ROOT / "real-card.png"))', 1)
t = t.replace('"floor-vs-base.png"', '"real-vs-base.png"', 1)
p.write_text(t, encoding='utf-8')
print('pair now uses the real window card')
