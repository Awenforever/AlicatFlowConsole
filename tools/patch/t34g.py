from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
th = root / "alicat_console" / "ui" / "theme.py"
tt = th.read_text(encoding="utf-8")
old = "        border-radius: 0; spacing: 3px; padding: 4px 18px;"
new = "        border-radius: 0; spacing: 3px; padding: 0px;"
assert old in tt, "theme anchor"
tt = tt.replace(old, new, 1)
th.write_text(tt, encoding="utf-8")

mw = root / "alicat_console" / "ui" / "main_window.py"
t = mw.read_text(encoding="utf-8")
old2 = "        toolbar.setMaximumHeight(48)"
new2 = ("        # A QToolBar turns its QSS padding into layout margins on all four"
        " sides:\n"
        "        # the horizontal 18 px also landed top and bottom and squashed the"
        " buttons\n"
        "        # to 10 px.  The padding is zeroed in the theme; the inset is set"
        " here.\n"
        "        toolbar.setMaximumHeight(46)\n"
        "        if toolbar.layout() is not None:\n"
        "            toolbar.layout().setContentsMargins(18, 4, 18, 4)")
assert old2 in t, "main anchor"
t = t.replace(old2, new2, 1)
mw.write_text(t, encoding="utf-8")
print("toolbar margins set in code")