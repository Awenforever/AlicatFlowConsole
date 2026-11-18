from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")

# --- list: sign above the unit, value keeps its digits ---
old = """        self.unit = QLabel(self.display_unit())
        self.unit.setStyleSheet("font-size:11.2px; color:#667085;")
        actual_row.addWidget(self.actual)
        actual_row.addWidget(self.unit, 0, Qt.AlignBottom)"""
new = """        self.unit = QLabel(self.display_unit())
        self.unit.setStyleSheet("font-size:11.2px; color:#667085;")
        # A negative reading keeps its digits and puts the sign above the
        # unit, so the number never slides sideways when the sign appears.
        self.actual_sign = QLabel("")
        self.actual_sign.setStyleSheet(
            "font-size:12px; font-weight:700; color:#C0322F;")
        unit_col = QVBoxLayout()
        unit_col.setContentsMargins(0, 0, 0, 0)
        unit_col.setSpacing(0)
        unit_col.addWidget(self.actual_sign)
        unit_col.addWidget(self.unit)
        actual_row.addWidget(self.actual)
        actual_row.addLayout(unit_col)
        actual_row.addStretch(0)"""
assert old in t, "list actual row anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("list sign column added")