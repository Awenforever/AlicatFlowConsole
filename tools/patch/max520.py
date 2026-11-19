from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
t = t.replace('    GRID_CARD_MAX = 580.0', '    GRID_CARD_MAX = 520.0', 1)
p.write_text(t, encoding='utf-8')
print('max 520')