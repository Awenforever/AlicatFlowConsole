
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# the strip owns the separator before the memory chip, so its gap is the same
# row spacing every other separator gets
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
old = """        row.addWidget(self.poll_icon)
        row.addWidget(self.poll_label)"""
new = """        row.addWidget(self.poll_icon)
        row.addWidget(self.poll_label)
        # The memory chip lives outside this strip (it is a status-bar item),
        # but its separator belongs to the same rhythm as every other one.
        self.memory_sep = self._sep()
        row.addWidget(self.memory_sep)"""
assert old in text, "poll anchor"
text = text.replace(old, new, 1)
text = text.replace(
    """        # No right margin: the memory chip lives outside this strip and the
        # separator before it must sit 6 px away like every other one.
        row.setContentsMargins(16, 0, 0, 0)""",
    """        # No right margin: the last item is the separator that introduces
        # the memory chip, so the strip ends flush at 8 px after 轮询.
        row.setContentsMargins(16, 0, 0, 0)""")
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "ui" / "main_window.py"
text2 = p2.read_text(encoding="utf-8")
old2 = """        chip_layout.setContentsMargins(6, 0, 14, 0)
        # 6 px on both sides of the separator, exactly like the strip's own.
        chip_layout.setSpacing(6)
        chip_layout.addWidget(self.status_strip.right_separator(), 0,
                              Qt.AlignVCenter)
        chip_layout.addWidget(self.memory_chip, 0, Qt.AlignVCenter)"""
new2 = """        # The separator is the strip's last item; this holder only adds the
        # matching 8 px before the chip.
        chip_layout.setContentsMargins(8, 0, 14, 0)
        chip_layout.setSpacing(0)
        chip_layout.addWidget(self.memory_chip, 0, Qt.AlignVCenter)"""
assert old2 in text2, "chip anchor"
text2 = text2.replace(old2, new2, 1)
p2.write_text(text2, encoding="utf-8")
print("memory separator moved into the strip")
