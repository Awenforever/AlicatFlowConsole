
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
target = root / "alicat_console" / "ui" / "dialogs.py"
text = target.read_text(encoding="utf-8")
start = text.index("        combo = FlatCombo()")
end = text.index("        if self.available_columns:\n            combo.setToolTip(")
block = (root / "tools" / "patch" / "mapping_combo.py").read_text(encoding="utf-8")
text = text[:start] + block + text[end:]
# collect: an empty column means unbound
text = text.replace(
    "            column = str(column or text(2) or \"A\").upper()",
    "            column = str(column or \"\").upper()")
target.write_text(text, encoding="utf-8")
print("patched")
