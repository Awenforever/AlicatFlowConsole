
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "transport.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "transport_block2.py").read_text(encoding="utf-8")
start = text.index("    def transact_lines(")
end = text.index("    def transact(self, command: str")
text = text[:start] + block + text[end:]
if "\nimport re\n" not in text:
    text = text.replace("import time", "import re\nimport time", 1)
p.write_text(text, encoding="utf-8")
print("transact_lines rewritten byte-wise")
