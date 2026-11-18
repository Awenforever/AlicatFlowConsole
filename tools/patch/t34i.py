from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")

c = root / "alicat_console" / "ui" / "components.py"
ct = c.read_text(encoding="utf-8")
old = """        # QStatusBar adds a 3 px frame margin, so a 52 px strip would overflow
        # the 52 px bar and put its text axis 3 px below the docked widgets.
        self.setFixedHeight(46)"""
new = """        # QStatusBar adds a 3 px frame margin, so the strip must be the bar
        # minus those margins or its text axis drifts against the docked
        # memory chip.  38 - 2*3 = 32.
        self.setFixedHeight(32)"""
assert old in ct, "strip height"
ct = ct.replace(old, new, 1)
c.write_text(ct, encoding="utf-8")

m = root / "alicat_console" / "ui" / "main_window.py"
mt = m.read_text(encoding="utf-8")
old2 = "        self.setFixedHeight(24)"
assert old2 in mt, "chip height"
mt = mt.replace(old2, "        self.setFixedHeight(20)", 1)

# T34: the operator asked for 36 px, not the 31 the padding fix produced
old3 = "        toolbar.setMaximumHeight(46)"
new3 = "        toolbar.setFixedHeight(36)"
assert old3 in mt, "toolbar height"
mt = mt.replace(old3, new3, 1)
m.write_text(mt, encoding="utf-8")
print("status strip and toolbar heights unified")