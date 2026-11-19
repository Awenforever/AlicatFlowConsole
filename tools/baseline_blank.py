"""Is the minimum tile still the frozen baseline? Compare blank shares."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")


def blank_share(path):
    img = QImage(str(ROOT / path))
    empty = 0
    total = img.width() * img.height()
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.red() >= 250 and c.green() >= 250 and c.blue() >= 250:
                empty += 1
    return img.width(), img.height(), empty / total


for name in ("card-baseline.png", "card-current.png", "blank-300.png"):
    try:
        w, h, share = blank_share(name)
        print(f"{name:20} {w}x{h}  blank {100 * share:.2f}%")
    except Exception as exc:
        print(name, "error", exc)
