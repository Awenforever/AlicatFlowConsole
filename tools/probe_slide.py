
"""Sample the marker geometry while a condition switch is replayed."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-slide-home"
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow
app = QApplication([])
cfg = load_config(None)
w = MainWindow(cfg, demo=True,
               excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010)
w.show()
app.processEvents()
w.select_index(1)
app.processEvents()
print("start y=", w._row_indicator.geometry().y())
w._slide_row_indicator(1, 4)
start = time.monotonic()
frames = []
while time.monotonic() - start < 0.55:
    app.processEvents()
    g = w._row_indicator.geometry()
    frames.append((round((time.monotonic() - start) * 1000), g.y(), g.height()))
    time.sleep(0.01)
seen = []
for f in frames:
    if not seen or seen[-1][1:] != f[1:]:
        seen.append(f)
print("unique states (ms, y, h):")
for s in seen:
    print("  ", s)
