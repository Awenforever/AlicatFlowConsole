
"""Health glyphs and footer gaps, on a bare StatusStrip (no timers fighting)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r122"
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtGui import QImage
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.components import StatusStrip

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
strip = StatusStrip()
strip.resize(1500, 46)
strip.show()
for _ in range(5): app.processEvents()

base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
def sig(tone):
    strip.set_health(tone)
    pix = strip.health_icon.pixmap().toImage()
    w, h = pix.width(), pix.height()
    white = 0; total = 0
    for y in range(h):
        for x in range(w):
            c = pix.pixelColor(x, y)
            if c.alpha() > 40:
                total += 1
                if c.lightness() > 200:
                    white += 1
    strip.health_icon.pixmap().save(base + rf"\h-{tone}.png")
    return w, h, total, white

for tone in ("ok", "warn", "error"):
    print(tone, sig(tone))

strip.set_health("ok")
for _ in range(4): app.processEvents()

# gaps between neighbouring items on the right half
row = strip.layout()
items = []
for i in range(row.count()):
    w = row.itemAt(i).widget()
    if w is not None and w.isVisible():
        items.append((i, w))
        items[-1] = (i, w)
print("--- right half ---")
right = [(i, w) for i, w in items if w.geometry().x() > strip.width() * 0.5]
for (i1, a), (i2, b) in zip(right, right[1:]):
    gap = b.geometry().x() - (a.geometry().x() + a.geometry().width())
    name_a = a.objectName() or (a.text()[:10] if isinstance(a, QLabel) else "icon")
    name_b = b.objectName() or (b.text()[:10] if isinstance(b, QLabel) else "icon")
    print(f"  {name_a!r:14} -> {name_b!r:14} gap={gap}")
print("row spacing:", row.spacing())
