
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "transport.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "transport_block.py").read_text(encoding="utf-8")
anchor = "    def transact(self, command: str, timeout_ms: int | None = None,"
assert anchor in text, "anchor"
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("transact_lines inserted")
