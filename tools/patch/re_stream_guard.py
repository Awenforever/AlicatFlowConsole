
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")
b = ROOT / "alicat_console" / "bus.py"
t = b.read_text(encoding="utf-8")
old = "class AlicatBus:\n    def __init__("
new = ("class AlicatBus:\n"
       "    # Class-level default so a bus built without __init__ (tests, tools)\n"
       "    # still refuses writes unless it explicitly left read-only mode.\n"
       "    read_only = True\n"
       "\n"
       "    def __init__(")
assert old in t
t = t.replace(old, new, 1)
b.write_text(t, encoding="utf-8")

p = ROOT / "tests" / "test_streaming.py"
x = p.read_text(encoding="utf-8")
old2 = "        bus._streaming = set()"
new2 = "        bus._streaming = set()\n        bus.read_only = False"
assert old2 in x
x = x.replace(old2, new2, 1)
p.write_text(x, encoding="utf-8")
print("streaming guard fixed")
