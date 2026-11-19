"""Full-window render for the operator's check."""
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
win.resize(1536, 900)
win.show()
for _ in range(8):
    app.processEvents()
print("toolbar", win.toolbar.height())
print("saved", win.grab().save(str(ROOT / "runtime" / "window-toolbar46.png")))
