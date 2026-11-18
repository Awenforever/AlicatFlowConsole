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
bar = win.statusBar()
print('toolbar h =', win.toolbar.height())
print('status h  =', bar.height(), 'strip h =', win.status_strip.height(), 'chip h =', win.memory_chip.height())
print('strip y =', win.status_strip.y(), 'chip y =', win.memory_chip.mapTo(bar, win.memory_chip.rect().topLeft()).y())
crop = bar.grab()
out = Path("docs/screens/t35-footer.png")
print('saved=', crop.save(str(out)))
full = Path("docs/screens/t34-t35-bars.png")
print('saved=', win.grab().save(str(full)))