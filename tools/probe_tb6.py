import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import MainWindow
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1360, 700)
win.show()
app.processEvents()
tb = win.toolbar
tb.setStyleSheet('QToolBar { padding-left: 18px; padding-right: 18px;'
                 ' padding-top: 4px; padding-bottom: 4px; }')
app.processEvents()
print('layout =', tb.layout().contentsMargins(), 'h =', tb.height())
for action in tb.actions()[:2]:
    w = tb.widgetForAction(action)
    if w: print(' button', action.text(), w.geometry())