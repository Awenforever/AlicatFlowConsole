from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''    GRID_CARD_MIN = 240.0
    GRID_CARD_MAX = 392.0'''
assert old in t, 'card bounds anchor'
new = '''    # The operator wants big tiles: the smallest tile is the 300 px design
    # itself, the largest is half again as wide before the list takes over.
    GRID_CARD_MIN = 300.0
    GRID_CARD_MAX = 460.0'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('card bounds 300..460')