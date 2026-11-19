from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\render_board.py')
t = p.read_text(encoding='utf-8')
t = t.replace('for width in (440, 700, 1100):', 'for width in (440, 700, 1100, 1600):')
p.write_text(t, encoding='utf-8')
print('board widths extended')