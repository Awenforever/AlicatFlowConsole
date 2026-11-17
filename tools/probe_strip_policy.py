
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r95"
from PySide6.QtWidgets import QApplication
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
s = win.status_strip
for name in ("condition_title", "mode_label", "device_label"):
    w = getattr(s, name)
    print(name, "hint", w.sizeHint().width(), "min", w.minimumWidth(),
          "actual", w.width(), "policy", w.sizePolicy().horizontalPolicy(),
          "text", w.text())
row = s.layout()
print("row count:", row.count(), "spacing:", row.spacing())
for i in range(min(6, row.count())):
    it = row.itemAt(i)
    w = it.widget()
    print(" ", i, type(w).__name__ if w else "spacer",
          w.text()[:10] if (w is not None and hasattr(w, "text")) else "",
          "stretch", row.stretch(i))
