
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_round22.py"
text = p.read_text(encoding="utf-8")
# tests must not open a modal box: they exercise the non-interactive proposal path
text = text.replace(
    '            host, device, "C2H4 (SLPM)", column="E"',
    '            host, device, "C2H4 (SLPM)", column="E", interactive=False')
text = text.replace(
    '        MainWindow._declared_from_header(host, device, "CH4 (SLPM)", column="E")',
    '        MainWindow._declared_from_header(\n            host, device, "CH4 (SLPM)", column="E", interactive=False)')
p.write_text(text, encoding="utf-8")
print("tests adjusted")
