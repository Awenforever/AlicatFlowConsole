
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r28"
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
for i, m in enumerate(cfg.excel.mappings):
    m.associated = i == 0          # only the first device bound
cols = [("H", "CH4 MFC (sccm)"), ("I", "C2H4 MFC (sccm)")]
dlg = SettingsDialog(cfg, cols, None,
                     stats_provider=lambda: {"memory_mb": 200, "peak_mb": 260,
                                             "level": "ok", "trend_points": 100,
                                             "log_rows": 20, "poll_ms": 200},
                     snapshot_for=lambda _i: None)
dlg.show()
for _ in range(4):
    app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
dlg.grab().save(base + r"\gset-dashboard-v2.png")
print("rows:", len(dlg._dash_rows), "hint:", dlg._dash_hint.text())
