from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\blank_metric.py')
t = p.read_text(encoding='utf-8')
old = 'for width in (CardBoard.GRID_CARD_MIN, 300, 340, 380, 420, CardBoard.GRID_CARD_MAX):'
assert old in t
new = 'for width in (300, 330, 360, 390, 420, 460):'
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('metric sweeps every 30 px')