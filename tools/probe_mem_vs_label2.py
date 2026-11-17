
"""QLabel vs MemoryChip, real Windows platform + app stylesheet."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r176"
from PySide6.QtWidgets import QApplication, QLabel, QWidget, QHBoxLayout
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MemoryChip

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
host = QWidget(); row = QHBoxLayout(host)
label = QLabel("内存"); label.setObjectName("statusText")
label2 = QLabel("轮询"); label2.setObjectName("statusText")
chip = MemoryChip(); chip.set_text_font(label); chip.set_stats(178, "ok")
for w in (label, label2): row.addWidget(w)
row.addWidget(chip)
host.resize(420, 46); host.show()
end = time.monotonic() + 0.8
while time.monotonic() < end: app.processEvents()

img = host.grab().toImage()
ratio = img.width() / host.width()

def ink(x0, w):
    xs0 = int(x0 * ratio); ww = int(w * ratio)
    ys = []
    for y in range(img.height()):
        for x in range(xs0, min(xs0 + ww, img.width())):
            c = img.pixelColor(x, y)
            if c.alpha() > 40 and c.lightness() < 150:
                ys.append(y)
    return (min(ys), max(ys), max(ys) - min(ys) + 1) if ys else None

for name, w in (("label 内存", label), ("label 轮询", label2), ("chip", chip)):
    g = w.geometry()
    print(f"{name:10} font_px={w.font().pixelSize() if hasattr(w,'font') else '?'} "
          f"geom={g.x()},{g.y()},{g.width()},{g.height()} ink={ink(g.x(), g.width())}")
print("chip font px:", chip._font().pixelSize(), "| ratio:", round(ratio, 2))
