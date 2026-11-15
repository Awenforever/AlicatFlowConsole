
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

# import QLayout
old_imp = "from PySide6.QtWidgets import (\n    QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QFrame,"
assert old_imp in text
text = text.replace(old_imp,
    "from PySide6.QtWidgets import (\n    QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QFrame,\n    QLayout,", 1)

# hug the content instead of stretching the rows
old_tail = '''        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.button(QDialogButtonBox.Ok).setText("关闭")
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
'''
assert old_tail in text
text = text.replace(old_tail,
    '''        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.button(QDialogButtonBox.Ok).setText("关闭")
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

        # Without this the dialog keeps a surplus height and spreads it over
        # the text rows, which is what opened the blank bands between blocks.
        layout.setSizeConstraint(QLayout.SetFixedSize)
''', 1)
p.write_text(text, encoding="utf-8")
print("about layout hugs content")
