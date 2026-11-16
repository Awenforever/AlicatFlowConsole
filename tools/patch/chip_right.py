
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        # 16 px from the window edge, the same distance the health glyph
        # keeps on the left.
        chip_layout.setContentsMargins(2, 0, 16, 0)"""
new = """        # The value must end as far from the right edge as the health glyph
        # sits from the left (18 px); the status bar swallows 5 px of margin.
        chip_layout.setContentsMargins(2, 0, 21, 0)"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("right margin tuned")
