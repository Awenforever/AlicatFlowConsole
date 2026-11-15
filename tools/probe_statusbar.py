
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r26"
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
w = MainWindow(cfg, demo=True,
               excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010)
w.show()
for _ in range(25):
    app.processEvents()
w._refresh_memory_chip()
for _ in range(6):
    app.processEvents()
bar = w.statusBar()
img = bar.grab()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
img.save(base + r"\statusbar.png")
chip = w.memory_chip
print("bar", bar.width(), bar.height(), "chip y", chip.mapTo(bar, chip.rect().topLeft()).y(),
      "chip h", chip.height(), "centered delta",
      abs((chip.mapTo(bar, chip.rect().topLeft()).y() + chip.height() / 2) - bar.height() / 2))
w.stop_worker() if hasattr(w, "stop_worker") else None
