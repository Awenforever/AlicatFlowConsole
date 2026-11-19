"""Header crops, 4x, baseline vs current."""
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
a = QImage(str(ROOT / "card-baseline.png")).copy(0, 0, 300, 36)
b = QImage(str(ROOT / "card-current.png")).copy(0, 0, 300, 36)
sheet = QImage(300 * 2 + 8, 36 * 4 + 8, QImage.Format_ARGB32)
sheet.fill(QColor("#CCCCCC"))
p = QPainter(sheet)
p.drawImage(0, 0, a.scaled(1200, 144, Qt.IgnoreAspectRatio, Qt.FastTransformation)
            .copy(0, 0, 600, 144))
p.drawImage(608, 0, b.scaled(1200, 144, Qt.IgnoreAspectRatio, Qt.FastTransformation)
            .copy(0, 0, 600, 144))
p.end()
print("saved", sheet.save(str(ROOT / "header-zoom.png")))
