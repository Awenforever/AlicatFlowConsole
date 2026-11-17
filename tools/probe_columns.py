
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-col-home"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow
app = QApplication([])
cfg = load_config(None)
w = MainWindow(cfg, demo=False, excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010)
w.show()
app.processEvents()
w._measure_column_minimums()
w._fit_table_columns()
app.processEvents()
t = w.table
print("viewport", t.viewport().width())
for c in range(t.columnCount()):
    hdr = t.horizontalHeaderItem(c).text() if t.horizontalHeaderItem(c) else "?"
    print(c, repr(hdr[:14]), "w=", t.columnWidth(c), "min=", (w._column_min_widths[c] if c < len(w._column_min_widths) else None))
print("hscroll", t.horizontalScrollBar().maximum())
