from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")
old = """                for column, value in enumerate(values):
                    self.port_candidates.setItem(row, column, _item(value, editable=False))"""
new = """                for column, value in enumerate(values):
                    item = _item(value, editable=False)
                    item.setTextAlignment(Qt.AlignCenter)
                    self.port_candidates.setItem(row, column, item)"""
assert old in t, "candidates anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("T32 applied")