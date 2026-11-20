
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\persist_probe.py')
t = p.read_text(encoding='utf-8')
old = '''first.main_split.setSizes([300, 452])'''
assert old in t
new = '''# A real drag marks the ratio as the operator's own; the automatic 52/48
# balance then leaves it alone.
first._note_splitter_drag()
first.main_split.setSizes([300, 452])'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe marks the ratio as a user choice')
