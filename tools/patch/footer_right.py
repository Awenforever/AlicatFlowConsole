
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "footer_right_block.py").read_text(encoding="utf-8")
start = text.index("        # Right-hand statistics as compact pills")
end = text.index("        # Footer texts change at runtime and the strip layout is often not")
text = text[:start] + block + "\n" + text[end:]
p.write_text(text, encoding="utf-8")
print("right footer rebuilt without pills")
