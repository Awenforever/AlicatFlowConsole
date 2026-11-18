from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")

# T34: the toolbar was a 56 px band for a 20 px icon row
old = "        toolbar.setMinimumHeight(56)"
new = "        toolbar.setMinimumHeight(44)"
assert old in t
t = t.replace(old, new, 1)
old_icon = "        toolbar.setIconSize(QSize(20, 20))"
new_icon = "        toolbar.setIconSize(QSize(18, 18))"
assert old_icon in t
t = t.replace(old_icon, new_icon, 1)

# T35: the status strip carried 52 px of mostly empty band
old2 = "        self.statusBar().setFixedHeight(52)"
new2 = "        self.statusBar().setFixedHeight(38)"
assert old2 in t
t = t.replace(old2, new2, 1)
old3 = "        self.TOAST_BOTTOM_OFFSET = 64"
new3 = "        self.TOAST_BOTTOM_OFFSET = 50"
assert old3 in t
t = t.replace(old3, new3, 1)
p.write_text(t, encoding="utf-8")
print("T34 T35 applied")