
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtCore import Qt
from alicat_console.ui.icons import icon
app = QApplication([])
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
specs = [("ok", "check_circle", "#12B76A"),
         ("warn", "warning", "#B54708"),
         ("error", "error", "#F04438")]
canvas = QPixmap(96 * 3 + 40, 116)
canvas.fill(QColor("#FFFFFF"))
p = QPainter(canvas)
for i, (tag, glyph, color) in enumerate(specs):
    big = icon(glyph, color, 96).pixmap(96, 96)
    big.save(base + rf"\glyph-{tag}-96.png")
    p.drawPixmap(10 + i * 106, 10, big)
p.end()
canvas.save(base + r"\glyphs-row.png")
print("ok")
