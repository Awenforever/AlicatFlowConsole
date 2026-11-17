
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r94"
from PySide6.QtWidgets import QApplication, QLabel, QWidget
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1680, 1010); win.show()
end = time.monotonic() + 0.6
while time.monotonic() < end: app.processEvents()
strip = win.status_strip
row = strip.layout()
total_hint = 0
print("item hints:")
for i in range(row.count()):
    item = row.itemAt(i)
    w = item.widget()
    if w is not None:
        h = w.sizeHint().width()
        total_hint += h
        name = w.text()[:12] if isinstance(w, QLabel) else type(w).__name__
        if isinstance(w, QLabel) or w.objectName():
            print(f"  {i:2} {name!r:16} hint={h:4} actual={w.width():4}")
    else:
        sp = item.spacerItem()
        if sp is not None:
            total_hint += sp.sizeHint().width()
print("sum of hints:", total_hint, "strip width:", strip.width(),
      "spacing:", row.spacing(), "count:", row.count())
