"""Compare element positions between the baseline card and a zoomed card."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")


def bbox(img, predicate, y0, y1):
    left, right, top, bottom = 10 ** 6, -1, 10 ** 6, -1
    for y in range(y0, min(y1, img.height())):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if predicate(c):
                left = min(left, x)
                right = max(right, x)
                top = min(top, y)
                bottom = max(bottom, y)
    if right < 0:
        return None
    return left, top, right, bottom


def is_reading(c):
    return c.blue() > 150 and c.red() < 120 and c.green() < 160


def is_text(c):
    return (c.red() + c.green() + c.blue()) / 3 < 120


base = QImage(str(ROOT / "zoom-1.00.png"))
for name in ("1.45", "0.86"):
    other = QImage(str(ROOT / f"zoom-{name}.png"))
    print(f"--- {name} ---")
    for label, pred, band in (("reading", is_reading, (int(444 * 0.38), int(444 * 0.68))),
                              ("header text", is_text, (0, int(444 * 0.12)))):
        a = bbox(base, pred, *band)
        b = bbox(other, pred, *band)
        print(f"  {label:12} base={a} zoom={b}")
