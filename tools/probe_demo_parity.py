
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r29"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
for m in cfg.excel.mappings:
    m.associated = False
    m.auto_associated = False
win = MainWindow(cfg, demo=True, excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.show()
for _ in range(15):
    app.processEvents()
print("demo associated:", [m.associated for m in win.cfg.excel.mappings])
print("targets for first condition:", len(win.conditions[0].targets) if win.conditions else "no conditions")
print("mode:", win.demo)
win.stop_worker()
