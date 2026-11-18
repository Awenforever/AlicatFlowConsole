from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
mw = root / "alicat_console" / "ui" / "main_window.py"
t = mw.read_text(encoding="utf-8")
old = "        toolbar.setFixedHeight(46)"
assert old in t, "fixed anchor"
t = t.replace(old, "        toolbar.setMaximumHeight(48)", 1)
mw.write_text(t, encoding="utf-8")
th = root / "alicat_console" / "ui" / "theme.py"
tt = th.read_text(encoding="utf-8")
tt = tt.replace("border-radius: 0; spacing: 3px; padding: 6px 18px;",
                "border-radius: 0; spacing: 3px; padding: 4px 18px;", 1)
tt = tt.replace("border-radius: 9px; padding: 5px 11px; color: #344054;",
                "border-radius: 9px; padding: 4px 11px; color: #344054;", 1)
th.write_text(tt, encoding="utf-8")
print("toolbar height left to Qt with smaller padding")