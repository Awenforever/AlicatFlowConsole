
"""Render the dial at full size exactly as it appears in the card."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import FlowGauge

app = QApplication([])
install_chinese_font()
g = FlowGauge()
g.perfect = True
g.resize(300, 240)
g.show()
app.processEvents()
g.set_values(300.0, 300.0, 500.0, 2.0, "sccm", "#316CF4")
shots = []
for tick in range(150):
    g._advance_particles()
    if tick % 25 == 20:
        shots.append(g.grab())
w, h = shots[0].width(), shots[0].height()
strip = QPixmap(w * len(shots), h)
strip.fill(Qt.white)
p = QPainter(strip)
for i, pix in enumerate(shots):
    p.drawPixmap(i * w, 0, pix)
p.end()
out = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\grain-real.png"
strip.save(out)
print("saved", out, strip.width(), strip.height())
