from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = "        self.toolbar = toolbar"
new = ("        self.toolbar = toolbar\n"
       "        # Qt turns QToolBar padding into equal margins on all four"
       " sides, so the\n"
       "        # horizontal inset is a spacer widget instead of a stylesheet"
       " value.\n"
       "        lead = QWidget(toolbar)\n"
       "        lead.setFixedWidth(14)\n"
       "        toolbar.addWidget(lead)")
assert old in t, "toolbar anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("leading spacer added")