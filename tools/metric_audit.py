"""Show what the old normalised metric hid."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")
W, H = 600, 444

small = QImage(str(ROOT / "native-min.png")).scaled(W, H, Qt.IgnoreAspectRatio,
                                                     Qt.SmoothTransformation)
large = QImage(str(ROOT / "native-max.png")).scaled(W, H, Qt.IgnoreAspectRatio,
                                                     Qt.SmoothTransformation)

all_total = ink_total = 0
all_n = ink_n = ink_px = 0
hard = 0
for y in range(H):
    for x in range(W):
        a, b = small.pixelColor(x, y), large.pixelColor(x, y)
        d = (abs(a.red() - b.red()) + abs(a.green() - b.green())
             + abs(a.blue() - b.blue())) / 3
        all_total += d
        all_n += 1
        if d > 8:
            hard += 1
        # "ink" = either image is not plain background here
        if min(a.red(), a.green(), a.blue()) < 235 or min(b.red(), b.green(), b.blue()) < 235:
            ink_total += d
            ink_n += 1
            ink_px += 1

print(f"mean over ALL pixels        : {all_total / all_n:6.2f}   (what I reported)")
print(f"pixels differing by >8      : {hard:5} / {all_n} = {100 * hard / all_n:.1f}%")
print(f"mean over INK pixels only   : {ink_total / max(1, ink_n):6.2f}")
print(f"ink pixels                  : {ink_px} = {100 * ink_px / all_n:.1f}% of the card")
