
from pathlib import Path
p = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\probe_dash_t6.py")
t = p.read_text(encoding="utf-8")
old = 'out = r"C:\\\\Users\\\\king_\\\\AppData\\\\Local\\\\Temp\\\\dash_t6.png"'
new = 'out = "docs/screens/dash-t6.png"'
assert old in t, "out anchor"
t = t.replace(old, new, 1)
t = t.replace('print("saved", out, "rows:", len(dlg._dash_rows))',
              'Path(out).parent.mkdir(parents=True, exist_ok=True)\nok = dlg.grab().save(out)\nprint("saved", ok, Path(out).resolve(), "rows:", len(dlg._dash_rows))')
t = t.replace("import os, sys", "import os, sys\nfrom pathlib import Path")
p.write_text(t, encoding="utf-8")
print("probe path fixed")
