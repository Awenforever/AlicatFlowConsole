
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "protocol.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "manufacturer_block.py").read_text(encoding="utf-8")
anchor = "def data_table_unit("
assert anchor in text, "anchor"
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("parse_manufacturer added")
