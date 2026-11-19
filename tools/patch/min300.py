from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
old = '    GRID_CARD_MIN = 240.0'
assert old in t
t = t.replace(old, '    GRID_CARD_MIN = 300.0', 1)
p.write_text(t, encoding='utf-8')
print('min tile 300 (the frozen baseline size)')