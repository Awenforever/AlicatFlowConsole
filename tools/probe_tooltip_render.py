import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtCore import Qt
from alicat_console.config import load_config
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog
from alicat_console.ui.help_dialog import HelpDialog
from alicat_console.ui.components import TooltipPopup
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1360, 760)
win.show()
app.processEvents()
dialogs = [SettingsDialog(cfg), DiagnosticsDialog(cfg, None, [], read_only=True), HelpDialog()]
texts = []
for widget in [win] + dialogs:
    for child in widget.findChildren(QWidget):
        t = child.toolTip()
        if t and t not in texts:
            texts.append(t)
print('unique tooltips:', len(texts))
tiles = []
for text in texts:
    popup = TooltipPopup()
    popup.label.setText(text)
    popup.label.setFixedSize(popup._measure(text))
    popup.layout().activate()
    popup.show()
    app.processEvents()
    pix = popup.grab()
    img = pix.toImage()
    total = 0
    count = 0
    for y in range(0, img.height(), 3):
        for x in range(0, img.width(), 3):
            c = img.pixelColor(x, y)
            total += (c.red() + c.green() + c.blue()) / 3
            count += 1
    mean = total / max(1, count)
    tiles.append((text, pix, mean))
    popup.close()
dark = [t for t in tiles if t[2] < 90]
print('dark tiles:', len(dark))
for text, _pix, mean in dark[:10]:
    print('  DARK', round(mean, 1), repr(text[:40]))
print('brightest', round(max(t[2] for t in tiles), 1), 'darkest', round(min(t[2] for t in tiles), 1))