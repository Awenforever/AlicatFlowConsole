from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = 'logging.FileHandler(path, encoding="utf-8")'
assert old in t, 'handler anchor'
new = 'logging.FileHandler(path, encoding="utf-8-sig")'
t = t.replace(old, new, 1)
a.write_text(t, encoding='utf-8')
print('app.log now starts with a BOM')