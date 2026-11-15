
"""Sheet-aware picker and the unknown-unit warning, end to end."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r32"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()
win = MainWindow(cfg, demo=False, excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.show()
for _ in range(20):
    app.processEvents()
cols = win._available_columns
print("picker entries:", len(cols), "| sample:", cols[:2])
print("sheet-qualified:", any("!" in k for k, _ in cols))
logs = []
win._append_log = lambda level, text, *a, **k: logs.append((level, text))
win.change_device_source("ch4_main", cols[7][0], "Line 1 SP", interactive=False)
print("warning logged:", [t for lvl, t in logs if lvl == "WARN"])
win.stop_worker()
