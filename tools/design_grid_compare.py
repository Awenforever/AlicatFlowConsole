"""Compare the two tiles on the design grid (300x222) instead of the largest."""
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
PAGE = QColor("#E9EDF3")
DW, DH = 300, 222


def box(img):
    left, top, right, bottom = img.width(), img.height(), -1, -1
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - PAGE.red()) + abs(c.green() - PAGE.green())
                    + abs(c.blue() - PAGE.blue())) > 6:
                left = min(left, x); right = max(right, x)
                top = min(top, y); bottom = max(bottom, y)
    return left, top, right - left + 1, bottom - top + 1


def load(name):
    img = QImage(str(ROOT / name))
    l, t, w, h = box(img)
    return img.copy(l, t, w, h).scaled(DW, DH, Qt.IgnoreAspectRatio,
                                       Qt.SmoothTransformation)


a = load("bm-240.png")
b = load("bm-460.png")
for threshold in (24, 32, 48, 64):
    worst, over, total = 0, 0, 0
    for y in range(DH):
        for x in range(DW):
            ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
            d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
                 + abs(ca.blue() - cb.blue())) / 3
            total += d
            worst = max(worst, d)
            if d > threshold:
                over += 1
    if threshold == 24:
        print(f"grid {DW}x{DH} mean {total / (DW * DH):.2f} worst {worst:.0f}")
    print(f"  over {threshold:3}: {over:5} of {DW * DH} ({100 * over / (DW * DH):.2f}%)")

diff = QImage(DW, DH, QImage.Format_ARGB32)
diff.fill(QColor("#000000"))
for y in range(DH):
    for x in range(DW):
        ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
             + abs(ca.blue() - cb.blue())) / 3
        if d > 48:
            diff.setPixelColor(x, y, QColor(255, 0, 0))
        elif d > 12:
            diff.setPixelColor(x, y, QColor(255, 120, 0))
diff.save(str(ROOT / "bm-design-diff.png"))
print("saved bm-design-diff.png")
