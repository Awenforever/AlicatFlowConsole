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
print('toolbar h =', tb.height(), 'hint', tb.sizeHint().height())
for child in tb.findChildren(type(tb.widgetForAction(tb.actions()[0])) if tb.actions() else object):
    pass
for action in tb.actions()[:8]:
    w = tb.widgetForAction(action)
    if w is not None:
        print(f'  widget {w.__class__.__name__:<16} h={w.height():>4} hint={w.sizeHint().height():>4} min={w.minimumSizeHint().height()}')
for child in tb.children():
    if hasattr(child, 'height') and hasattr(child, 'sizeHint') and not hasattr(child, 'actions'):
        try:
            print(f'  child {child.__class__.__name__:<16} h={child.height():>4}')
        except Exception:
            pass