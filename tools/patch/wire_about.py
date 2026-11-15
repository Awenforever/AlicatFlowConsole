
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) export the new dialog
d = root / "alicat_console" / "ui" / "dialogs.py"
t = d.read_text(encoding="utf-8")
print("AboutDialog exported already?", "__all__" in t)

# 2) main window: use the new dialog
m = root / "alicat_console" / "ui" / "main_window.py"
text = m.read_text(encoding="utf-8")
old_import = "from .dialogs import (\n    DeviceConfigDialog, DeviceScanDialog, DiagnosticsDialog,"
assert old_import in text
text = text.replace(old_import,
    "from .dialogs import (\n    AboutDialog, DeviceConfigDialog, DeviceScanDialog, DiagnosticsDialog,", 1)

old_body = '''    def show_about(self) -> None:
        QMessageBox.about(
            self, "关于",
            f"Alicat 多气体工况控制台 v{__version__}\\n\\n"
            "通过 Alicat ASCII 串口协议控制多台 MFC；\\n"
            "支持 Excel 列映射、上一/下一工况、全归零、\\n"
            "回读校验、自动重连和只读安全模式。\\n\\n"
            "不是安全仪表，不能替代物理急停和硬件联锁。",
        )
'''
if old_body not in text:
    raise SystemExit("about body not found")
text = text.replace(old_body,
    '    def show_about(self) -> None:\n'
    '        AboutDialog(self).exec()\n', 1)
m.write_text(text, encoding="utf-8")
print("main window wired")
