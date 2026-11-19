import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
from alicat_console.ui.main_window import MainWindow
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
win = MainWindow(cfg, demo=True)
win.resize(1360, 760)
win.show()
for _ in range(5):
    app.processEvents()
out = root / "runtime" / "fixed-style.png"
print('saved=', win.grab().save(str(out)))