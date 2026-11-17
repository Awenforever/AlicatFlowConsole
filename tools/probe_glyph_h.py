
"""Glyph height: CJK chars of 轮询 vs 内存, same grab."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r175"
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
img = win.grab().toImage()
ratio = full = img.width() / win.width()

def cols_with_ink(x0, x1, y0, y1):
    out = []
    for x in range(x0, x1):
        for y in range(y0, y1):
            c = img.pixelColor(x, y)
            if c.alpha() > 40 and c.lightness() < 150:
                out.append((x, y)); break
    return out

def ink_height(x0, x1, y0, y1):
    ys = [y for x in range(x0, x1) for y in range(y0, y1)
          if img.pixelColor(x, y).alpha() > 40 and img.pixelColor(x, y).lightness() < 150]
    return (min(ys), max(ys), max(ys) - min(ys) + 1) if ys else None

poll = win.status_strip.poll_label
pm = poll.mapTo(win, poll.rect().topLeft())
chip = win.memory_chip
cm = chip.mapTo(win, chip.rect().topLeft())
# device pixels
px0 = int(pm.x() * ratio); py0 = int((pm.y() - 4) * ratio)
cx0 = int(cm.x() * ratio); cy0 = int((cm.y() - 4) * ratio)
# 轮询 = first two CJK glyphs: ~ 2 chars * 16.5px
print("轮询 CJK ink:", ink_height(px0, px0 + 34, py0, py0 + 30))
print("内存 CJK ink:", ink_height(cx0, cx0 + 34, cy0, cy0 + 30))
print("poll x,y dev:", px0, py0, "chip x,y dev:", cx0, cy0)
