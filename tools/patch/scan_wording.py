
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")
text = text.replace('self._scan_progress = "正在只读扫描串口与 Unit A–Z"',
                    'self._scan_progress = "正在扫描串口与 Unit A–Z"')
text = text.replace('self.progress.setText("正在只读扫描串口与 Unit A–Z…")',
                    'self.progress.setText("正在扫描串口与 Unit A–Z…")')
p.write_text(text, encoding="utf-8")
print("remaining 只读扫描 occurrences:", text.count("只读扫描"))
