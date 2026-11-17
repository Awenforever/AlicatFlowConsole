
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r178"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
end = time.monotonic() + 1.5
while time.monotonic() < end: app.processEvents()
bar = win.statusBar()
poll = win.status_strip.poll_label
chip = win.memory_chip
pl = poll.mapTo(win, poll.rect().topLeft())
cl = chip.mapTo(win, chip.rect().topLeft())
full = win.grab(); ratio = full.width() / win.width()
x0 = int((pl.x() - 40) * ratio); y0 = int((cl.y() - 8) * ratio)
w = int((cl.x() + chip.width() - pl.x() + 90) * ratio); h = int(44 * ratio)
crop = full.copy(x0, y0, w, h).scaled(w * 3, h * 3, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
crop.save(born + r"\footer-mem-zoom.png")
print("crop", crop.width(), crop.height())
