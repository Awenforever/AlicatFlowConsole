import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtCore import Qt
app = QApplication.instance() or QApplication([])
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime')
a = QImage(str(root / 'card-baseline.png'))
b = QImage(str(root / 'card-current.png'))
sheet = QImage(a.width() * 4 + 16, a.height() * 2 + 24, QImage.Format_ARGB32)
sheet.fill(QColor('#EEEEEE'))
p = QPainter(sheet)
p.drawImage(0, 0, a.scaled(a.width() * 2, a.height() * 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
p.drawImage(a.width() * 2 + 16, 0, b.scaled(b.width() * 2, b.height() * 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
p.end()
print('saved', sheet.save(str(root / 'baseline-vs-current.png')))