
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

old = "DASH_VALUE_WIDTH = 76"
new = """# Per-column widths so a 7-digit totalizer still fits in its cell.
DASH_COLUMN_WIDTHS = (58, 84, 76, 68, 88, 92, 88, 104, 56, 58)"""
assert old in text
text = text.replace(old, new, 1)

old_h = """            if index == 0:
                header.addWidget(label, 1)
            elif index == len(columns) - 1:
                label.setFixedWidth(56)
                header.addWidget(label)
            else:
                label.setFixedWidth(DASH_VALUE_WIDTH)
                label.setAlignment(Qt.AlignCenter)
                header.addWidget(label)"""
new_h = """            if index == 0:
                header.addWidget(label, 1)
            elif index == len(columns) - 1:
                label.setFixedWidth(56)
                header.addWidget(label)
            else:
                label.setFixedWidth(DASH_COLUMN_WIDTHS[index - 1])
                label.setAlignment(Qt.AlignCenter)
                header.addWidget(label)"""
assert old_h in text, "header anchor"
text = text.replace(old_h, new_h, 1)

old_r = """        for value in cells:
            label = QLabel(str(value))
            label.setObjectName("dashValue")
            label.setFixedWidth(DASH_VALUE_WIDTH)
            label.setAlignment(Qt.AlignCenter)
            line.addWidget(label)"""
new_r = """        for index, value in enumerate(cells):
            label = QLabel(str(value))
            label.setObjectName("dashValue")
            label.setFixedWidth(DASH_COLUMN_WIDTHS[index])
            label.setAlignment(Qt.AlignCenter)
            line.addWidget(label)"""
assert old_r in text, "row anchor"
text = text.replace(old_r, new_r, 1)
p.write_text(text, encoding="utf-8")
print("dashboard widths per column")
