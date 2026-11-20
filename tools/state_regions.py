"""Where do the two min states differ?"""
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
a = QImage(str(ROOT / "state-constructed.png"))
b = QImage(str(ROOT / "state-applied.png"))
print("sizes", a.size(), b.size())
regions = {"header": (0, 35), "setpoint": (35, 60), "dial": (60, 200), "meta": (200, 222)}
for name, (y0, y1) in regions.items():
    over = 0
    worst = 0
    for y in range(y0, y1):
        for x in range(a.width()):
            ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
            d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
                 + abs(ca.blue() - cb.blue())) / 3
            worst = max(worst, d)
            if d > 8:
                over += 1
    print(f"  {name:9} pixels>8 {over:5}  worst {worst:.0f}")
img = QImage(a.width() * 2 + 12, a.height(), QImage.Format_ARGB32)
img.fill(QColor("#DDDDDD"))
p = QPainter(img)
p.drawImage(0, 0, a)
p.drawImage(a.width() + 12, 0, b)
p.end()
print("saved", img.scaled(img.width() * 2, img.height() * 2, Qt.KeepAspectRatio,
                          Qt.SmoothTransformation).save(str(ROOT / "state-pair.png")))
