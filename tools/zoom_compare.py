"""Side-by-side and difference view of the baseline card vs a zoomed one."""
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
base = QImage(str(ROOT / "zoom-base.png"))
sheet = QImage(base.width() * 3, base.height(), QImage.Format_ARGB32)
sheet.fill(QColor("#F2F2F2"))
p = QPainter(sheet)
p.drawImage(0, 0, base)
for index, scale in enumerate(("1.45", "0.86")):
    other = QImage(str(ROOT / f"zoom-{scale}.png"))
    p.drawImage(base.width() * (index + 1), 0, other)
    # difference strip along the bottom of that panel
    for y in range(0, base.height(), 2):
        for x in range(0, base.width(), 2):
            a, b = base.pixelColor(x, y), other.pixelColor(x, y)
            delta = (abs(a.red() - b.red()) + abs(a.green() - b.green())
                     + abs(a.blue() - b.blue())) / 3
            if delta > 24:
                p.fillRect(base.width() * (index + 1) + x, y, 2, 2,
                           QColor(255, 0, 0, 120))
p.end()
print("saved", sheet.save(str(ROOT / "zoom-compare.png")))
