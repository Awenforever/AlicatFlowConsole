
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "bus.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "bus_table_block.py").read_text(encoding="utf-8")
anchor = "    def scan(self) -> list[dict[str, Any]]:"
assert anchor in text, "anchor"
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("bus.read_data_table added")
