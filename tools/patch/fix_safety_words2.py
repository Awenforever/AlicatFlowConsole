
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")
# remove the leftover empty placeholder field row
old = '        field(3, 0, "", QWidget())\n'
if old in t:
    t = t.replace(old, "", 1)
    p.write_text(t, encoding="utf-8")
    print("placeholder row removed")
else:
    print("no placeholder row")
# also make sure hard_shut default is on for existing configs
c = ROOT / "alicat_console" / "models.py"
m = c.read_text(encoding="utf-8")
m = m.replace("    hard_shut: bool = False", "    hard_shut: bool = True", 1)
c.write_text(m, encoding="utf-8")
print("hard_shut default true")
