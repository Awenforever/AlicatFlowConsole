
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "protocol.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "parse_table_block.py").read_text(encoding="utf-8")
start = text.index("def parse_data_table(")
end = text.index("def setpoint_tolerance(")
text = text[:start] + block + text[end:]
p.write_text(text, encoding="utf-8")
print("parse_data_table replaced")
