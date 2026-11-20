
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\persist_probe.py')
t = p.read_text(encoding='utf-8')
old = '''first._note_splitter_drag()
first.main_split.setSizes([300, 452])'''
assert old in t
new = '''first._note_splitter_drag()
print("before setSizes:", first.main_split.sizes(), "win", first.width())
first.main_split.setSizes([300, 452])
print("after setSizes :", first.main_split.sizes())
first.resize(760, 700)
for _ in range(6):
    app.processEvents()
print("after resize   :", first.main_split.sizes(), "win", first.width())'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe prints splitter transitions')
