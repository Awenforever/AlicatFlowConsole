
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r102"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1680, 1010); win.show(); win.raise_(); win.activateWindow()
end = time.monotonic() + 1.5
while time.monotonic() < end: app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
full = win.grab()
full.save(base + r"\win-full.png")
bar_y = win.statusBar().mapTo(win, win.statusBar().rect().topLeft()).y()
crop = full.copy(0, bar_y, full.width(), win.statusBar().height())
crop.save(base + r"\footer-real.png")
print("window:", full.width(), full.height(), "footer y:", bar_y, "crop:", crop.width(), crop.height())
