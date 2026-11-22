from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'list_probe2.py'
t = p.read_text(encoding='utf-8')
t = t.replace('print("after init", win.cfg.ui_view_mode, win.cfg.ui_view_mode_manual, "board", win.card_board.mode)', 'win.resize(1500, 900)' + chr(10) + 'win.show()' + chr(10) + 'for _ in range(25):' + chr(10) + '    app.processEvents()' + chr(10) + 'print("after show", win.cfg.ui_view_mode, win.cfg.ui_view_mode_manual, "board", win.card_board.mode, "panel", win._panel_width())')
p.write_text(t, encoding='utf-8')
print('trace probe shows window')