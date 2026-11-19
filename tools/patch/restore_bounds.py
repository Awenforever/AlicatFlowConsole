from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
t = t.replace('    GRID_CARD_MAX = 520.0', '    GRID_CARD_MAX = 460.0', 1)
t = t.replace('        scale = max(0.7, min(2.2, float(scale)))', '        scale = max(0.8, min(1.6, float(scale)))', 1)
t = t.replace('        scale = max(0.70, min(2.20, float(scale)))', '        scale = max(0.86, min(1.45, float(scale)))', 1)
p.write_text(t, encoding='utf-8')
print('bounds 240..460, clamps restored')