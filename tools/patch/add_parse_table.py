
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "protocol.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "parse_table_block.py").read_text(encoding="utf-8")
anchor = "def setpoint_tolerance("
assert anchor in text, "anchor"
text = text.replace(anchor, block + anchor, 1)
if "import re" not in text.split("\n\n")[0] and not text.startswith('"""'):
    pass
if "\nimport re\n" not in text:
    text = text.replace("from __future__ import annotations",
                        "from __future__ import annotations\n\nimport re", 1)
p.write_text(text, encoding="utf-8")
print("parse_data_table added")
