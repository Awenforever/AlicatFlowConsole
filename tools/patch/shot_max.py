
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '''        window.show()
        window.maximize_to_work_area()'''
assert old in t
t = t.replace(old, '''        window.show()
        window.showMaximized()''', 1)
p.write_text(t, encoding='utf-8')
print('screenshot path uses native maximise')
