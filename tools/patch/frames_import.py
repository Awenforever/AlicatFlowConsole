
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '''    from PySide6.QtCore import QTimer

    out = _Path(folder)'''
assert old in t
new = '''    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    out = _Path(folder)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('QApplication imported in frame probe')
