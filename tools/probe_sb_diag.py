
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r33"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()
win = MainWindow(cfg, demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
for _ in range(25):
    app.processEvents()
win._refresh_memory_chip()
for _ in range(6):
    app.processEvents()

bar = win.statusBar()
img = bar.grab()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
img.save(base + r"\sb-now.png")

chip = win.memory_chip
pos = chip.mapTo(bar, chip.rect().topLeft())
print("bar h:", bar.height())
print("chip rect in bar:", pos.x(), pos.y(), chip.width(), chip.height())
print("chip center y:", pos.y() + chip.height()/2, " bar center:", bar.height()/2)

# measure each status item's vertical centre
from PySide6.QtWidgets import QLabel
strip = win.status_strip
spos = strip.mapTo(bar, strip.rect().topLeft())
print("strip rect in bar:", spos.x(), spos.y(), strip.width(), strip.height())
for name in ("condition_title", "poll_label", "hold_label", "device_label"):
    w = getattr(strip, name, None)
    if w is None: continue
    p = w.mapTo(bar, w.rect().topLeft())
    print(f"  {name}: y={p.y()} h={w.height()} centre={p.y()+w.height()/2} font={w.font().pointSizeF()}")
print("chip font:", chip.font().pointSizeF(), "family:", chip.font().family())
print("poll font:", strip.poll_label.font().pointSizeF(), "family:", strip.poll_label.font().family())
win.stop_worker()
