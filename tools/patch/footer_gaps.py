
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
old = "        row.setContentsMargins(16, 0, 16, 0)"
new = "        # No right margin: the memory chip lives outside this strip and the\n        # separator before it must sit 6 px away like every other one.\n        row.setContentsMargins(16, 0, 0, 0)"
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "ui" / "main_window.py"
text2 = p2.read_text(encoding="utf-8")
old2 = "        chip_layout.setContentsMargins(0, 0, 14, 0)"
new2 = "        chip_layout.setContentsMargins(6, 0, 14, 0)"
assert old2 in text2
text2 = text2.replace(old2, new2, 1)
p2.write_text(text2, encoding="utf-8")
print("gaps aligned")
