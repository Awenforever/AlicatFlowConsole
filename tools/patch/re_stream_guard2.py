
from pathlib import Path
p = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console") / "tests" / "test_streaming.py"
t = p.read_text(encoding="utf-8")
old = '        bus2._streaming = {"F"}'
new = '        bus2._streaming = {"F"}\n        bus2.read_only = False'
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("ok")
