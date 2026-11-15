
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "about_dialog.py").read_text(encoding="utf-8")
anchor = "class DiagnosticsDialog(QDialog):"
assert anchor in text
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("about dialog added")
