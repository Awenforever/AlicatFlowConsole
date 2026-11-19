from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''    GRID_CARD_MIN = 240.0
    GRID_CARD_MAX = 460.0'''
assert old in t, 'bounds anchor'
new = '''    # The smallest tile IS the approved baseline card: at the minimum grid
    # width the operator must see exactly the layout that was frozen.
    GRID_CARD_MIN = 300.0
    GRID_CARD_MAX = 460.0'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('min tile = baseline 300x222')