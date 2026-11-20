"""Grid card at a narrow panel: baseline vs current."""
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
a = QImage(str(ROOT / "cmp-gbase-card.png"))
b = QImage(str(ROOT / "cmp-gcur-card.png"))
print("baseline card", a.width(), "x", a.height(), "ratio", round(a.width() / a.height(), 3))
print("current  card", b.width(), "x", b.height(), "ratio", round(b.width() / b.height(), 3))
H = max(a.height(), b.height())
sheet = QImage(a.width() + b.width() + 16, H, QImage.Format_ARGB32)
sheet.fill(QColor("#D8DCE3"))
p = QPainter(sheet)
p.drawImage(0, 0, a)
p.drawImage(a.width() + 16, 0, b)
p.end()
print("saved", sheet.save(str(ROOT / "cmp-grid-cards.png")))
