
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

text = text.replace(
    "\n        # Without this the dialog keeps a surplus height and spreads it over\n"
    "        # the text rows, which is what opened the blank bands between blocks.\n"
    "        layout.setSizeConstraint(QLayout.SetFixedSize)\n", "\n", 1)

old = '''            path.setWordWrap(True)
            path.setToolTip(value)'''
new = '''            path.setWordWrap(True)
            # A wrapped label reports a height for its narrowest width, which
            # made the whole card 200 px tall.  Pin a usable width instead.
            path.setMinimumWidth(420)
            path.setToolTip(value)'''
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("about sizing corrected")
