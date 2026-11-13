
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-pulse-home2"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow
app = QApplication([])
cfg = load_config(None)
w = MainWindow(cfg, demo=True, excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010); w.show(); app.processEvents()
w.select_index(2); app.processEvents()
def s(tag):
    ind = w._row_indicator; g = ind.geometry()
    print(f"{tag}: y={g.y()} h={g.height()} glow={getattr(ind,'_glow',None)}")
s("settled")
w._pulse_row_indicator()
s("pulse-t0")
start = time.monotonic()
for mark in (0.05, 0.10, 0.18, 0.26, 0.34, 0.50):
    while time.monotonic() - start < mark:
        app.processEvents(); time.sleep(0.004)
    app.processEvents(); s(f"pulse-t{int(mark*1000)}")
