
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r93"
from PySide6.QtWidgets import QApplication, QLabel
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
labels = [w for w in strip.findChildren(QLabel) if w.isVisible() and w.text()]
print("visible labels:", len(labels))
for w in sorted(labels, key=lambda x: x.geometry().x()):
    g = w.geometry()
    print(f"  {w.text()[:16]!r:20} x={g.x():4} y={g.y():2} w={g.width():4} h={g.height():2} parent={w.parent().objectName() or type(w.parent()).__name__}")
img = strip.grab()
img.save(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\sb-strip.png")
print("strip grab:", img.width(), img.height())
