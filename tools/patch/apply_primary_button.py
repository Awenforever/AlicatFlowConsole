from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "primary_button.py").read_text(encoding="utf-8")
anchor = "class DiagnosticsDialog(QDialog):"
text = text.replace(anchor, block + anchor, 1)
text = text.replace('        self.repair_btn = QPushButton("一键修复")\n        self.repair_btn.setObjectName("primary")',
                    '        self.repair_btn = PrimaryButton("一键修复")', 1)
p.write_text(text, encoding="utf-8")
print("primary button added")