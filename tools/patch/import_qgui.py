from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
if 'QGuiApplication' not in t.split('class ')[0]:
    t = t.replace('from PySide6.QtGui import (', 'from PySide6.QtGui import (QGuiApplication, ', 1)
    p.write_text(t, encoding='utf-8')
    print('QGuiApplication imported')
else:
    print('already imported')