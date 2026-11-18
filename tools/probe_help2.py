import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QRect
from alicat_console.config import load_config
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.help_dialog import HelpDialog
from alicat_console.ui.main_window import MainWindow
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
dlg = HelpDialog()
dlg.resize(980, 640)
dlg.show()
app.processEvents()
index = dlg.index
print('row heights:', [index.sizeHintForRow(i) for i in range(index.count())])
print('visual rects:', [index.visualItemRect(index.item(i)).height() for i in range(index.count())])
shots = Path('docs/screens')
print('help saved=', dlg.grab().save(str(shots / 't37-help.png')))
crop = dlg.grab().copy(QRect(0, 0, 420, 300)).scaled(840, 600, Qt.KeepAspectRatio, Qt.SmoothTransformation)
print('crop saved=', crop.save(str(shots / 't37-help-index-zoom.png')))
cfg = load_config(root / 'config.rig.json')
win = MainWindow(cfg, demo=True)
win.resize(1360, 700)
win.show()
app.processEvents()
pix = win.grab()
bar = pix.copy(QRect(760, 0, 600, 38)).scaled(1800, 114, Qt.KeepAspectRatio, Qt.SmoothTransformation)
print('toolbar saved=', bar.save(str(shots / 't37-help-icon-zoom.png')))