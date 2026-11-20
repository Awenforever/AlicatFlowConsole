"""Baseline window vs current window: numbers and a side-by-side picture."""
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
a = QImage(str(ROOT / "cmp-base-window.png"))
b = QImage(str(ROOT / "cmp-cur-window.png"))
W, H = min(a.width(), b.width()), min(a.height(), b.height())
total = over = worst = 0
for y in range(H):
    for x in range(W):
        p, q = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(p.red() - q.red()) + abs(p.green() - q.green())
             + abs(p.blue() - q.blue())) / 3
        total += d
        worst = max(worst, d)
        if d > 8:
            over += 1
print(f"window {W}x{H}: mean {total / (W * H):.2f} worst {worst:.0f}"
      f" pixels>8 {over} ({100 * over / (W * H):.2f}%)")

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
            drawn.fillRect(x, y, 1, 1, QColor(255, 0, 0, 160))
drawn.end()
p.drawImage(W + 12, 0, overlay)
p.end()
print("saved", sheet.save(str(ROOT / "cmp-windows.png")))
