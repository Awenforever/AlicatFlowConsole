"""Baseline 300 vs current 300, side by side at native size."""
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
a = QImage(str(ROOT / "card-baseline.png"))
b = QImage(str(ROOT / "card-current.png"))
print("baseline", a.width(), a.height(), "current", b.width(), b.height())
w = a.width() + b.width() + 12
h = max(a.height(), b.height())
sheet = QImage(w * 2, h * 2, QImage.Format_ARGB32)
sheet.fill(QColor("#DADDE2"))
p = QPainter(sheet)
p.drawImage(0, 0, a.scaled(a.width() * 2, a.height() * 2, Qt.IgnoreAspectRatio,
                           Qt.SmoothTransformation))
p.drawImage((a.width() + 12) * 2, 0,
            b.scaled(b.width() * 2, b.height() * 2, Qt.IgnoreAspectRatio,
                     Qt.SmoothTransformation))
p.end()
print("saved", sheet.save(str(ROOT / "min-baseline-vs-current.png")))
