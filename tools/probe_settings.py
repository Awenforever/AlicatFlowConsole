
"""Render the reworked global settings dialog."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r18"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
dlg = SettingsDialog(cfg, [], None, stats_provider=lambda: {
    "memory_mb": 210, "working_set_mb": 260, "peak_mb": 300, "level": "ok",
    "trend_points": 1200, "log_rows": 380, "poll_ms": 200})
dlg.show()
for i in range(dlg.tabs.count()):
    pass
app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
print("tabs:", [dlg.tabs.tabText(i) for i in range(dlg.tabs.count())])
for index, name in ((0, "ports"), (1, "excel"), (2, "devices"), (5, "runtime")):
    dlg.tabs.setCurrentIndex(index)
    app.processEvents()
    dlg.grab().save(base + rf"\settings-{name}.png")
print("saved")
