"""Floor card vs baseline card: side by side plus a difference overlay."""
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
a = QImage(str(ROOT / "real-card.png"))
b = QImage(str(ROOT / "card-baseline.png"))
scale = 2
sheet = QImage(a.width() * 3 * scale + 24, a.height() * scale, QImage.Format_ARGB32)
sheet.fill(QColor("#CCCCCC"))
p = QPainter(sheet)
p.drawImage(0, 0, a.scaled(a.width() * scale, a.height() * scale,
                           Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
p.drawImage(a.width() * scale + 12, 0,
            b.scaled(b.width() * scale, b.height() * scale,
                     Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
overlay = a.scaled(a.width() * scale, a.height() * scale,
                   Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
drawn = QPainter(overlay)
for y in range(a.height()):
    for x in range(a.width()):
        ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
             + abs(ca.blue() - cb.blue())) / 3
        if d > 8:
            drawn.fillRect(x * scale, y * scale, scale, scale, QColor(255, 0, 0, 150))
drawn.end()
p.drawImage(a.width() * 2 * scale + 24, 0, overlay)
p.end()
print("saved", sheet.save(str(ROOT / "real-vs-base.png")))
