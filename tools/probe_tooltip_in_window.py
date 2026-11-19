import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QHelpEvent
from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
from alicat_console.ui.main_window import MainWindow
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
cfg.ui_view_mode = "grid"
win = MainWindow(cfg, demo=True)
win.resize(1360, 760)
win.show()
for _ in range(5):
    app.processEvents()
controller = app._flat_tooltip_controller
popup = controller.popup
gauge = None
for child in win.findChildren(QWidget):
    if "主仪表盘" in (child.toolTip() or ""):
        gauge = child
        break
print('gauge:', bool(gauge), 'tooltip:', repr(gauge.toolTip()) if gauge else '')
pos = gauge.rect().center()
QApplication.sendEvent(gauge, QHelpEvent(QEvent.ToolTip, pos, gauge.mapToGlobal(pos)))
for _ in range(20):
    app.processEvents()
print('popup visible:', popup.isVisible(), 'parent:', popup.parentWidget().__class__.__name__)
pix = win.grab()
origin = popup.mapTo(win, QPoint(0, 0))
rect = QRect(origin, popup.size()).intersected(pix.rect())
print('popup rect in window:', rect)
img = pix.toImage()
if rect.isValid() and rect.width() > 8:
    total = 0
    count = 0
    for y in range(rect.top() + 3, rect.bottom() - 3, 2):
        for x in range(rect.left() + 3, rect.right() - 3, 2):
            c = img.pixelColor(x, y)
            total += (c.red() + c.green() + c.blue()) / 3
            count += 1
    print('popup area luminance:', round(total / max(1, count), 1))
crop = pix.copy(rect.adjusted(-20, -20, 20, 20)) if rect.isValid() else pix
crop = crop.scaled(crop.width() * 2, crop.height() * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
out = root / "runtime" / "gauge-tooltip.png"
print('saved=', crop.save(str(out)))