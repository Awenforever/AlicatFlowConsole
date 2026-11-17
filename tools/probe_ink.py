
"""Ink height of 轮询 vs 内存 in the same grab."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r173"
from PySide6.QtWidgets import QApplication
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

full = win.grab().toImage()
ratio = full.width() / win.width()

def ink(rect_in_window, threshold=140):
    x0 = int(rect_in_window[0] * ratio); y0 = int(rect_in_window[1] * ratio)
    w = int(rect_in_window[2] * ratio); h = int(rect_in_window[3] * ratio)
    ys = []; xs = []
    for y in range(y0, min(y0 + h, full.height())):
        for x in range(x0, min(x0 + w, full.width())):
            c = full.pixelColor(x, y)
            if c.alpha() > 40 and c.lightness() < threshold:
                ys.append(y); xs.append(x)
    if not ys:
        return None
    return (min(ys), max(ys), max(ys) - min(ys) + 1, min(xs), max(xs))

poll = win.status_strip.poll_label
pm = poll.mapTo(win, poll.rect().topLeft())
print("轮询 ink:", ink((pm.x(), pm.y(), poll.width(), poll.height())))

chip = win.memory_chip
cm = chip.mapTo(win, chip.rect().topLeft())
print("chip ink:", ink((cm.x(), cm.y(), chip.width(), chip.height())))
print("poll geom:", pm.x(), pm.y(), poll.width(), poll.height())
print("chip geom:", cm.x(), cm.y(), chip.width(), chip.height())
