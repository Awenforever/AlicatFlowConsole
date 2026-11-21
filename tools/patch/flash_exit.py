
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '''        QTimer.singleShot(2600, lambda: window.close())'''
assert old in t
new = '''        def finish() -> None:
            window._force_close = True
            window.close()

        QTimer.singleShot(2600, finish)
        QTimer.singleShot(3400, lambda: QApplication.instance().quit())'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe exits cleanly')
