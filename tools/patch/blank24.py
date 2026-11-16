
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        # 8 px under the reserved strip: enough air to keep it off the card
        # edge without making the row taller than it needs to be.
        root.setContentsMargins(11, 16, 11, 8)"""
new = """        # 4 px under the reserved strip: the blank below the content comes to
        # 24 px (18 px strip + 4 px air + rounding), which is the slight
        # increase over the original 19 px that was asked for.
        root.setContentsMargins(11, 16, 11, 4)"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("bottom margin 8 -> 4")
