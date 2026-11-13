
"""Check the re-apply ripple: marker geometry frozen, ring actually painted."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-ripple2"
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
w.select_index(3)
app.processEvents()
ind = w._row_indicator
base = ind.geometry()
print("marker settled:", base.x(), base.y(), base.width(), base.height())
w._pulse_row_indicator()
start = time.monotonic()
geoms = set()
shots = []
while time.monotonic() - start < 0.65:
    app.processEvents()
    g = ind.geometry()
    geoms.add((g.x(), g.y(), g.width(), g.height()))
    ripple = getattr(w, "_indicator_ripple", None)
    if ripple is not None and ripple.isVisible():
        pm = ripple.grab()
        img = pm.toImage()
        painted = sum(1 for y in range(0, img.height(), 2)
                      for x in range(0, img.width(), 2)
                      if img.pixelColor(x, y).alpha() > 0)
        shots.append((round((time.monotonic() - start) * 1000),
                      round(ripple.progress_value(), 2), painted))
    time.sleep(0.01)
print("distinct marker geometries:", len(geoms))
print("ripple samples (ms, progress, painted px):")
for s in shots[::max(1, len(shots)//8)]:
    print("  ", s)
