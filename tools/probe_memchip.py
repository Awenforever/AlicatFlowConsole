
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r24"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui.theme import install_popup_rounding

app = QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
install_popup_rounding(app)
cfg = load_config(None)
w = MainWindow(cfg, demo=True,
               excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010)
w.show()
for _ in range(20):
    app.processEvents()
w._refresh_memory_chip()
for _ in range(4):
    app.processEvents()
chip = w.memory_chip
img = chip.grab()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
img.save(base + r"\memchip.png")
print("chip size", chip.width(), chip.height())
print("status bar height", w.statusBar().height())
