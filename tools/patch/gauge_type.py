from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
pairs = [
    ("        font.setPointSizeF(8.0 if w < 250 else 8.5)",
     "        font.setPointSizeF((8.0 if w < 250 else 8.5) * self.scale)"),
    ("        font.setPointSizeF(21 if w < 250 else 23)",
     "        font.setPointSizeF((21 if w < 250 else 23) * self.scale)"),
    ("        font.setPointSizeF(9.5 if w < 250 else 10.5)",
     "        font.setPointSizeF((9.5 if w < 250 else 10.5) * self.scale)"),
    ("        unit_top = h - 19",
     "        unit_top = h - int(round(19 * self.scale))"),
]
for old, new in pairs:
    assert old in text, old
    text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("gauge type scaled")