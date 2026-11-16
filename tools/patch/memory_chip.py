
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "memory_chip_block.py").read_text(encoding="utf-8")
start = text.index("class MemoryChip(QWidget):")
end = text.index("class SheetRail(QWidget):")
text = text[:start] + block + "\n" + text[end:]

# hand the chip the neighbouring label, and match the left margin on the right
old = "        self.memory_chip.set_text_font(self.status_strip.poll_label.font())"
new = "        self.memory_chip.set_text_font(self.status_strip.poll_label)"
assert old in text
text = text.replace(old, new, 1)
old2 = "        chip_layout.setContentsMargins(2, 0, 14, 0)"
new2 = ("        # 16 px from the window edge, the same distance the health glyph\n"
        "        # keeps on the left.\n"
        "        chip_layout.setContentsMargins(2, 0, 16, 0)")
assert old2 in text
text = text.replace(old2, new2, 1)

if "QFontMetricsF" not in text.split("class MemoryChip")[0]:
    text = text.replace("from PySide6.QtGui import (",
                        "from PySide6.QtGui import (\n    QFontMetricsF,", 1)
p.write_text(text, encoding="utf-8")
print("memory chip rewritten")
