from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'list_wide.py'
t = p.read_text(encoding='utf-8')
t = t.replace('print("panel", win._panel_width(), "card", card.width(), card.height(), "mode", win.card_board.mode)', 'print("window", win.width(), win.height(), "split", win.main_split.sizes(), "panel", win._panel_width(), "card", card.width(), card.height(), "mode", win.card_board.mode)')
p.write_text(t, encoding='utf-8')
print('wide probe prints split')