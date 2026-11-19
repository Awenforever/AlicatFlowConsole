import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPainter, QColor, QFont
from PySide6.QtCore import QRect, Qt
app = QApplication.instance() or QApplication([])
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
old = QImage(str(root / 'docs' / 'screens' / 'review-1536.png'))
new = QImage(str(root / 'runtime' / 'clean2.png'))
print('old', old.width(), old.height(), 'new', new.width(), new.height())
# same logical region: the left panel header + card corner
old_crop = old.copy(QRect(0, 40, 700, 180)).scaled(1400, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)
new_crop = new.copy(QRect(0, 50, 875, 225)).scaled(1400, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)
sheet = QImage(1400, 800, QImage.Format_ARGB32)
sheet.fill(QColor('#F0F0F0'))
p = QPainter(sheet)
p.drawImage(0, 0, old_crop)
p.drawImage(0, 400, new_crop)
f = QFont('Microsoft YaHei UI'); f.setPixelSize(20); p.setFont(f)
p.setPen(QColor('#111111'))
p.drawText(6, 24, 'BEFORE (review-1536.png)')
p.drawText(6, 424, 'NOW (clean2.png)')
p.end()
out = root / "runtime" / "compare-style.png"
print('saved=', sheet.save(str(out)))