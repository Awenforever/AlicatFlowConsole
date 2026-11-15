
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter, QPixmap, QColor
app = QApplication([])
from alicat_console.ui.icons import icon
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
canvas = QPixmap(420, 90); canvas.fill(QColor("#FFFFFF"))
p = QPainter(canvas)
for i, name in enumerate(("about", "settings", "sliders", "diagnostics")):
    p.drawPixmap(30 + i * 100, 20, icon(name, "#344054", 48).pixmap(48, 48))
p.end(); canvas.save(base + r"\icons-about.png")
print("ok")
