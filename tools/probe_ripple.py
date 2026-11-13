
"""Sample the re-apply ripple: geometry must stay put, only the ring moves."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-ripple-home"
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
print("settled:", base.x(), base.y(), base.width(), base.height())
w._pulse_row_indicator()
start = time.monotonic()
samples = []
while time.monotonic() - start < 0.6:
    app.processEvents()
    g = ind.geometry()
    samples.append((round((time.monotonic() - start) * 1000), round(ind.ripple_value(), 2),
                    g.x(), g.y(), g.width(), g.height()))
    time.sleep(0.01)
for s in samples[::min(6, len(samples))]:
    print(f"t={s[0]:>4}ms ripple={s[1]:.2f} geom={s[2]},{s[3]},{s[4]}x{s[5]}")
moved = { (s[2], s[3], s[4], s[5]) for s in samples }
print("distinct geometries:", len(moved))
