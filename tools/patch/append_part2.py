
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")
part2 = (root / "tools" / "patch" / "diag_part2.py").read_text(encoding="utf-8")
p.write_text(text.rstrip("\n") + "\n" + part2, encoding="utf-8")
print("part2 appended")
