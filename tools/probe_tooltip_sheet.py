import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QToolTip, QLabel
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont
from PySide6.QtCore import Qt, QPoint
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
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1360, 760)
win.show()
app.processEvents()
dialogs = [('settings', SettingsDialog(cfg)), ('diagnostics', DiagnosticsDialog(cfg, None, [], read_only=True)), ('help', HelpDialog())]
entries = []
for label, widget in [('main', win)] + dialogs:
    for child in widget.findChildren(QWidget):
        text = child.toolTip()
        if text and (text, label) not in [(t, l) for t, l, _ in entries]:
            entries.append((text, label, child))
print('entries:', len(entries))

controller = getattr(app, '_flat_tooltip_controller', None)
print('controller:', type(controller).__name__ if controller else None)
popup = controller.popup if controller else None
tiles = []
for text, owner, child in entries:
    popup.label.setText(text)
    popup.label.setFixedSize(popup._measure(text))
    popup.layout().activate()
    popup.setParent(child.window())
    popup.show()
    app.processEvents()
    tiles.append((text, owner, popup.grab()))
    popup.close()
print('rendered tiles:', len(tiles))

dark = []
for text, owner, pix in tiles:
    img = pix.toImage()
    total = 0
    count = 0
    for y in range(0, img.height(), 3):
        for x in range(0, img.width(), 3):
            c = img.pixelColor(x, y)
            total += (c.red() + c.green() + c.blue()) / 3
            count += 1
    mean = total / max(1, count)
    if mean < 120:
        dark.append((round(mean, 1), owner, text))
print('dark tiles:', len(dark))
for item in dark:
    print('  ', item[0], item[1], repr(item[2][:40]))