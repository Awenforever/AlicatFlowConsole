
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r124"
from PySide6.QtWidgets import QApplication, QFrame
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
end = time.monotonic() + 1.2
while time.monotonic() < end: app.processEvents()
bar = win.statusBar(); strip = win.status_strip
def gx(w):
    p = w.mapTo(bar, w.rect().topLeft())
    return p.x(), w.width()
px, pw = gx(strip.poll_label)
sx, sw = gx(strip.memory_sep)
cx, cw = gx(win.memory_chip)
print(f"poll->sep gap={sx-(px+pw)}  sep->chip gap={cx-(sx+sw)}")
row = strip.layout()
print("row spacing:", row.spacing(), "right margin:", row.contentsMargins().right())
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
full = win.grab(); ratio = full.width() / max(1, win.width())
top = bar.mapTo(win, bar.rect().topLeft()).y()
crop = full.copy(0, int(top*ratio), full.width(), int(bar.height()*ratio))
crop.save(base + r"\footer-real.png")
print("crop", crop.width(), crop.height())
