
"""Read-only audit: every visible footer text, its family, size and ink height."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-audit1"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
end = time.monotonic() + 1.5
while time.monotonic() < end: app.processEvents()

bar = win.statusBar()
labels = []
for host in (win.status_strip, win.memory_chip, bar):
    for w in host.findChildren(QLabel):
        if not w.isVisible() or not w.text().strip():
            continue
        if any(w is x[0] for x in labels):
            continue
        labels.append((w, w.text()))

img = bar.grab().toImage()
ratio = img.width() / max(1, bar.width())

def ink_height(w):
    p = w.mapTo(bar, w.rect().topLeft())
    x0 = int(p.x() * ratio); y0 = int(p.y() * ratio)
    x1 = int((p.x() + w.width()) * ratio); y1 = int((p.y() + w.height()) * ratio)
    ys = []
    for y in range(max(0, y0), min(y1, img.height())):
        for x in range(max(0, x0), min(x1, img.width())):
            c = img.pixelColor(x, y)
            if c.alpha() > 40 and c.lightness() < 190:
                ys.append(y)
    return (max(ys) - min(ys) + 1) if ys else 0

print(f"{'text':28} {'obj':14} {'family':20} {'px':>3} {'pt':>5} {'wt':>3} {'ink':>3}")
sizes = set(); fams = set(); inks = {}
for w, text in sorted(labels, key=lambda t: t[0].mapTo(bar, t[0].rect().topLeft()).x()):
    f = w.font()
    h = ink_height(w)
    print(f"{text[:26]:28} {w.objectName():14} {f.family()[:20]:20} "
          f"{f.pixelSize():>3} {f.pointSizeF():>5} {f.weight():>3} {h:>3}")
    sizes.add(f.pixelSize()); fams.add(f.family())
    inks.setdefault(h, []).append(text[:10])
print()
print("distinct pixel sizes:", sorted(sizes))
print("distinct families:", sorted(fams))
print("ink heights:", {k: v for k, v in sorted(inks.items())})
