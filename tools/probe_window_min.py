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
for mode in ('grid', 'list'):
    cfg.ui_view_mode = mode
    win = MainWindow(cfg, demo=True)
    win.show()
    app.processEvents()
    hint = win.minimumSizeHint()
    print(f'{mode}: window minimum = {hint.width()} x {hint.height()}, actual = {win.width()} x {win.height()}')
    for child in win.findChildren(type(win))[:0]:
        pass
    win.close()
    win.deleteLater()
    app.processEvents()