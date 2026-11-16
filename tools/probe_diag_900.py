
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r57"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
d = DiagnosticsDialog(default_config(), lambda: [], None, None)
d.resize(900, 600); d.show()
for _ in range(4): app.processEvents()
for idx, name in enumerate(("issues", "devices", "ports")):
    d.tabs.setCurrentIndex(idx)
    for _ in range(4): app.processEvents()
    d.grab().save(base + rf"\diag3-{name}-900.png")
print("saved")
