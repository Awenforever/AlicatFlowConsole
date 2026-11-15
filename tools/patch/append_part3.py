
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")
part3 = (root / "tools" / "patch" / "diag_part3.py").read_text(encoding="utf-8")
p.write_text(text.rstrip("\n") + "\n" + part3, encoding="utf-8")
print("part3 appended")
