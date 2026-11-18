from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = "        toolbar.setMinimumHeight(44)"
comment = "        # A toolbar is as tall as Qt chrome decides unless the height is"
comment2 = "        # pinned: its buttons are 33 px, the band was 69."
newv = "        toolbar.setFixedHeight(46)"
assert old in t, "anchor"
t = t.replace(old, comment + chr(10) + comment2 + chr(10) + newv, 1)
p.write_text(t, encoding="utf-8")
print("toolbar pinned to 46")