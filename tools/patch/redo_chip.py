
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# 1) re-apply the status-bar font sharing lost in the restore
old_chip = '''        self._used = 0.0
        self._level = "ok"
        self.setToolTip("内存占用")
'''
new_chip = '''        self._used = 0.0
        self._level = "ok"
        self._text_font = None
        self.setToolTip("内存占用")

    def set_text_font(self, font) -> None:
        """Draw with the same font the neighbouring status pills use."""
        self._text_font = font
        self.update()
'''
assert old_chip in text
text = text.replace(old_chip, new_chip, 1)

old_paint = '''        painter.setPen(QColor("#667085"))
        painter.setFont(self.font())'''
assert old_paint in text
text = text.replace(old_paint, '        painter.setPen(QColor("#667085"))\n'
                              '        painter.setFont(self._text_font or self.font())', 1)

old_wire = '''        chip_layout.addWidget(self.memory_chip, 0, Qt.AlignVCenter)'''
assert old_wire in text
text = text.replace(old_wire,
    '        chip_layout.addWidget(self.memory_chip, 0, Qt.AlignVCenter)\n'
    '        # Same font object as the pills, so the two cannot drift apart.\n'
    '        self.memory_chip.set_text_font(self.status_strip.poll_label.font())', 1)

# 2) shutil for the backup
text = text.replace("import re\nimport time\n", "import re\nimport shutil\nimport time\n", 1)

p.write_text(text, encoding="utf-8")
print("restored edits reapplied")
