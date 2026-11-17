
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r92"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1680, 1010); win.show()
for _ in range(25): app.processEvents()
win._refresh_memory_chip()
for _ in range(6): app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
bar = win.statusBar()
img = bar.grab()
img.save(base + r"\sb-r11.png")
print("bar:", img.width(), img.height())
