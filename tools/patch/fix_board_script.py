from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\render_board.py')
t = p.read_text(encoding='utf-8')
t = t.replace('from alicat_console.ui.main_window import DeviceBoard', 'from alicat_console.ui.main_window import CardBoard')
t = t.replace('board = DeviceBoard()', 'board = CardBoard()')
p.write_text(t, encoding='utf-8')
print('board class fixed')