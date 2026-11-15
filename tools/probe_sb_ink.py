
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r36"
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtCore import Qt
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
path = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx"
win = MainWindow(default_config(), demo=True, excel_path=path)
win.resize(1680, 1010); win.show()
for _ in range(25): app.processEvents()
win._refresh_memory_chip()
for _ in range(6): app.processEvents()

bar = win.statusBar()
raw = bar.grab()
flat = QPixmap(raw.size()); flat.fill(QColor("#FFFFFF"))
p = QPainter(flat); p.drawPixmap(0, 0, raw); p.end()
flat.save(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\sb-flat.png")
img = flat.toImage()

strip = win.status_strip
for name in ("skew_label", "poll_label", "hold_label"):
    w = getattr(strip, name)
    pos = w.mapTo(bar, w.rect().topLeft())
    print(f"{name}: x={pos.x()} y={pos.y()} w={w.width()} h={w.height()}")
    print("   bg top:", img.pixelColor(pos.x()+4, pos.y()+3).name(),
          " bg mid:", img.pixelColor(pos.x()+4, pos.y()+w.height()//2).name())

chip = win.memory_chip
cp = chip.mapTo(bar, chip.rect().topLeft())
print("chip:", cp.x(), cp.y(), chip.width(), chip.height())

def ink(x0, x1, y0, y1):
    rows = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = img.pixelColor(x, y)
            if c.red() < 200 and c.green() < 200 and c.blue() < 200:
                rows.append(y); break
    return (min(rows), max(rows), (min(rows)+max(rows))/2) if rows else None

pos = strip.poll_label.mapTo(bar, strip.poll_label.rect().topLeft())
print("poll ink:", ink(pos.x(), pos.x()+pos.x()*0+strip.poll_label.width()+pos.x(), pos.y(), pos.y()+34))
print("chip ink:", ink(cp.x(), cp.x()+chip.width(), cp.y()-6, cp.y()+chip.height()+6))
win.stop_worker()
