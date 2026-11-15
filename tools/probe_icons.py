
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter, QPixmap, QColor
from PySide6.QtCore import Qt
app = QApplication([])
from alicat_console.ui.icons import icon
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
canvas = QPixmap(360, 80)
canvas.fill(QColor("#FFFFFF"))
painter = QPainter(canvas)
for i, name in enumerate(("settings", "sliders")):
    pix = icon(name, "#344054", 48).pixmap(48, 48)
    painter.drawPixmap(30 + i * 160, 16, pix)
painter.end()
canvas.save(base + r"\icons-gear.png")
print("saved")
