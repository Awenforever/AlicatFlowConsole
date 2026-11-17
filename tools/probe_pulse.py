
"""Deterministic proof that the apply pulse really animates the rail."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-pulse-home"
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
if not w.conditions:
    print("no conditions")
    raise SystemExit(1)
w.select_index(2)
app.processEvents()

def sample(tag):
    ind = w._row_indicator
    g = ind.geometry()
    print(f"{tag}: visible={ind.isVisible()} x={g.x()} y={g.y()} w={g.width()} h={g.height()} glow={getattr(ind,'_glow',None)}")

sample("before")
# double-click the row that is already selected -> pulse path
w._on_cell_double_clicked(2, 0)
sample("t0")
start = time.monotonic()
for mark in (0.08, 0.16, 0.24, 0.40, 0.60):
    while time.monotonic() - start < mark:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()
    sample(f"t{int(mark*1000)}ms")
