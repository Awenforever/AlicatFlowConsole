from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
start = t.index("        # A toolbar is as tall as Qt chrome decides unless the height is")
end = t.index("        toolbar.setFixedHeight(36)", start) + len("        toolbar.setFixedHeight(36)") + 1
block = t[start:end]
assert "setFixedHeight(36)" in block, block[:80]
t = t[:start] + t[end:]
anchor = "        self.addToolBar(Qt.TopToolBarArea, toolbar)"
assert anchor in t
replacement = (anchor + chr(10) +
               "        # Pinned after addToolBar: adding it to a QMainWindow re-negotiates" + chr(10) +
               "        # the size constraints and cleared the fixed height." + chr(10) +
               "        toolbar.setFixedHeight(36)")
t = t.replace(anchor, replacement, 1)
p.write_text(t, encoding="utf-8")
print("toolbar height pinned after addToolBar")