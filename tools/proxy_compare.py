"""Pixel comparison of the two proxy-scaled captures."""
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
THRESHOLD = 24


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


small = QImage(str(ROOT / "bm-240.png"))
large = QImage(str(ROOT / "bm-460.png"))
sb, lb = box(small), box(large)
print("boxes", sb, lb)
a = small.copy(*sb)
b = large.copy(*lb)
W, H = b.width(), b.height()
a = a.scaled(W, H, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

worst, over, total = 0, 0, 0
worst_at = (0, 0)
diff = QImage(W, H, QImage.Format_ARGB32)
diff.fill(QColor("#000000"))
for y in range(H):
    for x in range(W):
        ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
        d = (abs(ca.red() - cb.red()) + abs(ca.green() - cb.green())
             + abs(ca.blue() - cb.blue())) / 3
        total += d
        if d > worst:
            worst, worst_at = d, (x, y)
        if d > THRESHOLD:
            over += 1
            diff.setPixelColor(x, y, QColor(255, 0, 0))
        elif d > 6:
            diff.setPixelColor(x, y, QColor(255, int(255 * (1 - d / THRESHOLD)), 0))
diff.save(str(ROOT / "bm-diff.png"))
b.save(str(ROOT / "bm-large-norm.png"))
print(f"grid {W}x{H} mean {total / (W * H):.2f} worst {worst:.0f} at {worst_at}")
print(f"over {THRESHOLD}: {over} of {W * H} ({100 * over / (W * H):.2f}%)")
