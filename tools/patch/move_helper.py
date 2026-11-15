
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

start = text.index("def fit_table_height(table: QTableWidget")
end = text.index("    def _card(self, title: str, hint: str = \"\") -> tuple:")
helper = text[start:end].rstrip("\n")
# remove it from inside the class body
text = text[:start] + text[end:]
# and put it at module level, above the dialog class
anchor = "class SettingsDialog(QDialog):"
text = text.replace(anchor, helper + "\n\n\n" + anchor, 1)
p.write_text(text, encoding="utf-8")
print("helper moved to module scope")
