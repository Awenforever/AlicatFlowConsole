from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\render_board.py')
t = p.read_text(encoding='utf-8')
t = t.replace('    board = CardBoard()' + chr(10) + '    board.mode = "grid"', '    board = CardBoard(mode="grid")')
p.write_text(t, encoding='utf-8')
print('board created in grid mode')