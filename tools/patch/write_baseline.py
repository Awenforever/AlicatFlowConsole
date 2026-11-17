
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "BASELINE.md"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "baseline_030.py").read_text(encoding="utf-8")
anchor = "\n## 交付物\n"
assert anchor in text
text = text.replace(anchor, "\n" + block + anchor.lstrip("\n"), 1)
p.write_text(text, encoding="utf-8")
print("baseline section written, chars:", len(text))
