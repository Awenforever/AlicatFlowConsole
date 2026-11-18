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
from alicat_console.ui.main_window import MainWindow
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1360, 700)
win.show()
app.processEvents()
pix = win.grab()
footer = pix.copy(QRect(0, pix.height() - 38, pix.width(), 38))
big = footer.scaled(footer.width() * 2, footer.height() * 2, Qt.KeepAspectRatio,
                    Qt.SmoothTransformation)
out = Path("docs/screens/t35-footer-zoom.png")
print('saved=', big.save(str(out)))