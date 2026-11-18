import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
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
bar = win.statusBar()
pix = bar.grab()
big = pix.scaled(pix.width() * 2, pix.height() * 2, Qt.KeepAspectRatio,
                 Qt.SmoothTransformation)
out = Path("docs/screens/t35-footer-zoom.png")
print('saved=', big.save(str(out)), big.width(), big.height())
print('strip geom', win.status_strip.geometry())
print('chip geom ', win.memory_chip.mapTo(bar, win.memory_chip.rect().topLeft()))