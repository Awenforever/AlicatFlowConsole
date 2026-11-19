import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMenu, QWidget
from PySide6.QtGui import QPalette, QColor
from alicat_console.config import load_config
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.components import TooltipPopup
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog
from alicat_console.ui.main_window import MainWindow, POPUP_STYLE
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1200, 700)
win.show()
app.processEvents()

def luminance(pix):
    img = pix.toImage()
    total = 0
    count = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            c = img.pixelColor(x, y)
            total += (c.red() + c.green() + c.blue()) / 3
            count += 1
    return total / max(1, count)

menu = QMenu(win)
menu.setStyleSheet(POPUP_STYLE)
palette = menu.palette()
palette.setColor(QPalette.Window, QColor('#FFFFFF'))
palette.setColor(QPalette.Base, QColor('#FFFFFF'))
palette.setColor(QPalette.Text, QColor('#1D2939'))
palette.setColor(QPalette.WindowText, QColor('#1D2939'))
palette.setColor(QPalette.ButtonText, QColor('#1D2939'))
menu.setPalette(palette)
menu.addAction('CH4')

settings = SettingsDialog(cfg)
settings.show()
app.processEvents()
diag = DiagnosticsDialog(cfg, None, [], read_only=True)
diag.show()
app.processEvents()

owners = [('main', win), ('menu', menu), ('settings', settings), ('diagnostics', diag)]
for name, owner in owners:
    popup = TooltipPopup()
    popup.setParent(owner)
    text = '表压 0.0 kPa'
    popup.label.setText(text)
    popup.label.setFixedSize(popup._measure(text))
    popup.layout().activate()
    popup.show()
    app.processEvents()
    print(f'{name:12} luminance={luminance(popup.grab()):.1f} labelcolour={popup.label.palette().color(popup.label.foregroundRole()).name()}')
    popup.close()