
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "memory_chip_labels.py").read_text(encoding="utf-8")
start = text.index("class MemoryChip(QWidget):")
end = text.index("class SheetRail(QWidget):")
text = text[:start] + block + "\n" + text[end:]
p.write_text(text, encoding="utf-8")
print("MemoryChip rebuilt from labels")
