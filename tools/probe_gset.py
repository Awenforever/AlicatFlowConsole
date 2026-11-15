
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r22"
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
    "memory_mb": 214, "working_set_mb": 262, "peak_mb": 305, "level": "ok",
    "trend_points": 1240, "log_rows": 386, "poll_ms": 200})
dlg.show(); app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
names = ["ports", "excel", "devices", "safety", "display", "runtime"]
for index, name in enumerate(names):
    dlg.tabs.setCurrentIndex(index)
    for _ in range(3):
        app.processEvents()
    dlg.grab().save(base + rf"\gset-{name}.png")
print("saved", [dlg.tabs.tabText(i) for i in range(dlg.tabs.count())])
