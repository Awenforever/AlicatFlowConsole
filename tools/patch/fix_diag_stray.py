
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")
text = text.replace("        self.setWindowTitle(\"诊断\")\nself_error_marker = None\n",
                    "        self.setWindowTitle(\"诊断\")\n", 1)
p.write_text(text, encoding="utf-8")
print("stray line removed")
