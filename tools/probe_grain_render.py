
"""Render the dial at several phases so the grain look can be judged."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-grain"
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtWidgets import QApplication
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import FlowGauge

app = QApplication([])
install_chinese_font()
g = FlowGauge()
g.perfect = True
g.resize(260, 210)
g.show()
app.processEvents()
g.set_values(300.0, 300.0, 500.0, 2.0, "sccm", "#316CF4")

shots = []
for tick in range(70):
    g._advance_particles()
    if tick % 10 == 5:
        shots.append(g.grab())

w, h = shots[0].width(), shots[0].height()
strip = QPixmap(w * len(shots), h)
strip.fill(Qt.white)
p = QPainter(strip)
for i, pix in enumerate(shots):
    p.drawPixmap(i * w, 0, pix)
p.end()
out = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\grain-strip.png"
strip.save(out)
print("saved", out, strip.width(), strip.height(), "grains", len(g._particles))