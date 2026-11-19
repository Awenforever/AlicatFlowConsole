"""Measure element heights in the normalised baseline vs zoom renders."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime")


def ink_rows(img, y0, y1, x0, x1, predicate):
    rows = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            if predicate(img.pixelColor(x, y)):
                rows.append(y)
                break
    return (min(rows), max(rows)) if rows else None


def dark(c):
    return (c.red() + c.green() + c.blue()) / 3 < 110


def blue(c):
    return c.blue() > 140 and c.red() < 120


base = QImage(str(ROOT / "zoom-1.00.png"))
for name in ("1.45", "0.86"):
    other = QImage(str(ROOT / f"zoom-{name}.png"))
    print(f"--- {name} ---")
    for label, pred, band in (("gas text", dark, (0, 60, 40, 200)),
                              ("reading", blue, (150, 320, 120, 420)),
                              ("meta row", dark, (300, 400, 40, 560))):
        y0, y1, x0, x1 = band
        a = ink_rows(base, y0, y1, x0, x1, pred)
        b = ink_rows(other, y0, y1, x0, x1, pred)
        if a and b:
            ha, hb = a[1] - a[0], b[1] - b[0]
            print(f"  {label:10} base h={ha:3} zoom h={hb:3} ratio={hb / max(1, ha):.2f}")
        else:
            print(f"  {label:10} base={a} zoom={b}")
