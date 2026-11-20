
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\fit_probe.py')
t = p.read_text(encoding='utf-8')
old = '''print("window minimum:", win.minimumWidth(), "x", win.minimumHeight())'''
assert old in t
new = '''print("window minimum:", win.minimumWidth(), "x", win.minimumHeight())
print("device_scroll min:", getattr(getattr(win, "device_scroll", None), "minimumWidth", lambda: "n/a")())
print("cfg mode:", win.cfg.ui_view_mode, "board mode:", win.card_board.mode)
print("right panel min:", win.right_panel.minimumWidth() if hasattr(win, "right_panel") else "n/a")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe prints the floor owners')
