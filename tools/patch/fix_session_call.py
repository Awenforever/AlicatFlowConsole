
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")
old = '''                self.session.log(
                    "INFO",
                    f"诊断修复：串口组 {port_fix.port_id} 的 "
                    f"{port_fix.old_port} 改为 {port_fix.new_port}。")'''
new = '''                self.session.event(
                    "INFO",
                    f"诊断修复：串口组 {port_fix.port_id} 的 "
                    f"{port_fix.old_port} 改为 {port_fix.new_port}。")'''
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("session call fixed")
