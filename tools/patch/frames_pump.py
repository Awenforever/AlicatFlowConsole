
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '''            split.setSizes([max(200, total - width), width])
            for _ in range(6):
                window.repaint()'''
assert old in t
new = '''            split.setSizes([max(200, total - width), width])
            for _ in range(6):
                QApplication.processEvents()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('frame probe pumps events')
