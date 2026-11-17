
"""Read-only: the pill labels (pressure / mixture) too."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-audit2"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.show()
end = time.monotonic() + 1.2
while time.monotonic() < end: app.processEvents()
strip = win.status_strip
print("all QLabel children of the strip:")
for w in strip.findChildren(QLabel):
    t = w.text().strip()
    if not t:
        continue
    f = w.font()
    print(f"  {w.objectName():16} visible={str(w.isVisible()):5} px={f.pixelSize():3} "
          f"family={f.family():20} weight={f.weight():3} text={t[:22]!r}")
print()
print("meta_row widgets:", strip.meta_row.count())
for i in range(strip.meta_row.count()):
    it = strip.meta_row.itemAt(i)
    w = it.widget()
    if w is not None:
        f = w.font()
        print(f"  pill[{i}] {type(w).__name__:10} px={f.pixelSize()} family={f.family()} "
              f"weight={f.weight()} text={w.text()[:18]!r} visible={w.isVisible()}")
