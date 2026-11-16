
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r121"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show(); win.raise_(); win.activateWindow()
end = time.monotonic() + 1.2
while time.monotonic() < end: app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
strip = win.status_strip

# health glyph per tone
for tone in ("ok", "warn", "error"):
    strip.set_health(tone)
    for _ in range(3): app.processEvents()
    pix = strip.health_icon.pixmap()
    pix.save(base + rf"\health-{tone}.png")
    print(tone, "icon", pix.width(), pix.height())
strip.set_health("ok")
for _ in range(4): app.processEvents()

full = win.grab()
ratio = full.width() / max(1, win.width())
top = win.statusBar().mapTo(win, win.statusBar().rect().topLeft()).y()
crop = full.copy(0, int(top * ratio), full.width(),
                 int(win.statusBar().height() * ratio))
crop.save(base + r"\footer-real.png")
print("crop", crop.width(), crop.height())

# separator count/spacing check
row = strip.layout()
seps = [row.itemAt(i).widget() for i in range(row.count())
        if row.itemAt(i).widget() is not None
        and row.itemAt(i).widget().objectName() == "statusSep"]
print("separators in strip:", len(seps))
