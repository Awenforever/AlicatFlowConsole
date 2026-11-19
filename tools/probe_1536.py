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
win.resize(1536, 864)
win.show()
for _ in range(6):
    app.processEvents()
split = win.main_split
print('window', win.width(), win.height())
print('splitter sizes', split.sizes())
for i in range(split.count()):
    w = split.widget(i)
    print(f'  panel {i} width={w.width()} min={w.minimumSizeHint().width()} right_edge={w.mapTo(win, w.rect().topRight()).x()}')
print('central width', win.centralWidget().width() if win.centralWidget() else None)
out = Path("docs/screens/review-1536.png")
print('saved=', win.grab().save(str(out)))