"""How much did the big reading actually grow?"""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")


def blue_box(path):
    img = QImage(str(ROOT / path))
    rows, cols = [], []
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.blue() > 150 and c.red() < 120 and c.green() < 170:
                rows.append(y)
                cols.append(x)
    if not rows:
        return None
    return (min(cols), min(rows), max(cols) - min(cols) + 1, max(rows) - min(rows) + 1)


a = blue_box("blank-300.png")
b = blue_box("blank-460.png")
print("reading bbox 300:", a)
print("reading bbox 460:", b)
if a and b:
    print(f"width x{b[2] / a[2]:.3f} height x{b[3] / a[3]:.3f}")
