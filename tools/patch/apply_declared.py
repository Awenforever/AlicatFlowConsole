
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
start = text.index("    def _declared_from_header(self, device, header: str,")
end = text.index("    @staticmethod\n    def _unit_factor(")
block = (root / "tools" / "patch" / "declared_header.py").read_text(encoding="utf-8")
p.write_text(text[:start] + block + text[end:], encoding="utf-8")
print("declared_from_header replaced")
