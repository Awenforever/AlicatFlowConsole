"""Highlight where the current card differs from the frozen baseline."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")
a = QImage(str(ROOT / "card-baseline.png"))
b = QImage(str(ROOT / "card-current.png"))
w, h = a.width(), a.height()
sheet = QImage(w * 2, h, QImage.Format_ARGB32)
sheet.fill(QColor("#FFFFFF"))
p = QPainter(sheet)
p.drawImage(0, 0, a)
p.drawImage(w, 0, b)
for y in range(h):
    for x in range(w):
        ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
             + abs(ca.blue() - cb.blue())) / 3
        if d > 8:
            p.fillRect(w + x, y, 1, 1, QColor(255, 0, 0, 160))
p.end()
sheet = sheet.scaled(sheet.width() * 2, sheet.height() * 2,
                     Qt.KeepAspectRatio, Qt.SmoothTransformation)
print("saved", sheet.save(str(ROOT / "card-diff.png")))
