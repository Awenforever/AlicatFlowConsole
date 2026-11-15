
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")
old = "        self.port_table.horizontalHeader().setSectionResizeMode(1, 3)"
new = ("        self.port_table.horizontalHeader().setSectionResizeMode(\n"
       "            1, QHeaderView.Stretch)")
assert old in text
text = text.replace(old, new, 1)
text = text.replace(
    "    QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,",
    "    QHeaderView, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,\n    QWidget,", 1)
p.write_text(text, encoding="utf-8")
print("header mode fixed")
