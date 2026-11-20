"""Baseline tree vs current tree, same window, same data."""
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
a = QImage(str(ROOT / "tree-baseline.png"))
b = QImage(str(ROOT / "tree-current.png"))
print("sizes", a.width(), a.height(), "|", b.width(), b.height())
W, H = min(a.width(), b.width()), min(a.height(), b.height())
total = over = worst = 0
rows = {}
for y in range(H):
    for x in range(W):
        p, q = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(p.red() - q.red()) + abs(p.green() - q.green())
             + abs(p.blue() - q.blue())) / 3
        total += d
        worst = max(worst, d)
        if d > 8:
            over += 1
            rows[y] = rows.get(y, 0) + 1
print(f"mean {total / (W * H):.2f}  worst {worst:.0f}  pixels>8: {over}")
hot = sorted(rows.items(), key=lambda kv: -kv[1])[:10]
print("worst rows:", hot)

sheet = QImage(W * 2 + 12, H, QImage.Format_ARGB32)
sheet.fill(QColor("#CCCCCC"))
p = QPainter(sheet)
p.drawImage(0, 0, a.copy(0, 0, W, H))
overlay = b.copy(0, 0, W, H)
drawn = QPainter(overlay)
for y in range(H):
    for x in range(W):
        ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
             + abs(ca.blue() - cb.blue())) / 3
        if d > 8:
            drawn.fillRect(x, y, 1, 1, QColor(255, 0, 0, 170))
drawn.end()
p.drawImage(W + 12, 0, overlay)
p.end()
print("saved", sheet.scaled(sheet.width() * 2, sheet.height() * 2,
                             Qt.KeepAspectRatio, Qt.SmoothTransformation)
      .save(str(ROOT / "tree-pair.png")))
