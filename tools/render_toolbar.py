"""Render the shell so the toolbar height can be checked before freezing."""
import os
import sys
from pathlib import Path

sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
win = MainWindow(load_config(ROOT / "config.rig.json"), demo=True)
win.resize(1360, 760)
win.show()
for _ in range(6):
    app.processEvents()

bar = win.toolbar
print("toolbar height:", bar.height(), "| geometry:", bar.geometry())
print("status strip height:", win.status_bar.height() if hasattr(win, "status_bar") else "?")
pixmap = win.grab()
crop = pixmap.copy(0, 0, pixmap.width(), 120)
print("saved", crop.save(str(ROOT / "runtime" / "toolbar-46.png")))
