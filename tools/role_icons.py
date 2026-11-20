"""Render the four role glyphs at card size for a visual check."""
import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
from alicat_console.ui.icons import role_icon

app = QApplication.instance() or QApplication([])
roles = [("fuel", "#D92D20"), ("diluent", "#175CD3"),
         ("coflow", "#6941C6"), ("unknown", "#B54708")]
scale = 6
cell = 18 * scale
sheet = QImage(cell * len(roles) + 20 * (len(roles) + 1), cell + 40, QImage.Format_ARGB32)
sheet.fill(QColor("#FFFFFF"))
p = QPainter(sheet)
for index, (role, color) in enumerate(roles):
    pix = role_icon(role, color, 18).pixmap(18, 18)
    x = 20 + index * (cell + 20)
    p.drawPixmap(x, 20, pix.scaled(cell, cell, Qt.KeepAspectRatio, Qt.SmoothTransformation))
p.end()
out = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\role-icons.png"
print(sheet.save(out), out)
