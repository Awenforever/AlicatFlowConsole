
"""Same word, two renderers: QLabel vs MemoryChip."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r174"
from PySide6.QtWidgets import QApplication, QLabel, QWidget, QHBoxLayout
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MemoryChip

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)

host = QWidget(); row = QHBoxLayout(host)
label = QLabel("内存"); label.setObjectName("statusText")
chip = MemoryChip(); chip.set_text_font(label); chip.set_stats(178, "ok")
row.addWidget(label); row.addWidget(chip)
host.resize(300, 46); host.show()
for _ in range(8): app.processEvents()

img = host.grab().toImage()
def ink(x0, w):
    ys = []
    for y in range(img.height()):
        for x in range(x0, min(x0 + w, img.width())):
            c = img.pixelColor(x, y)
            if c.alpha() > 40 and c.lightness() < 150:
                ys.append(y)
    return (min(ys), max(ys), max(ys) - min(ys) + 1) if ys else None

lg = label.geometry(); cg = chip.geometry()
print("label geom:", lg.x(), lg.y(), lg.width(), lg.height(), "ink:", ink(lg.x(), lg.width()))
print("chip  geom:", cg.x(), cg.y(), cg.width(), cg.height(), "ink:", ink(cg.x(), cg.width()))
print("label font px:", label.font().pixelSize(), "chip font px:", chip._font().pixelSize())
