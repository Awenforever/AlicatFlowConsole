
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r126"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
end = time.monotonic() + 1.2
while time.monotonic() < end: app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
strip = win.status_strip

def glyph_hash():
    img = strip.health_icon.pixmap().toImage()
    data = bytes(img.constBits())
    return hash(data) & 0xFFFFFF

seen = {}
win.state = "connected"
win._headline_tone = "ok"
win._update_mode_labels() if hasattr(win, "_update_mode_labels") else None
win._update_connection_pill()
end = time.monotonic() + 0.3
while time.monotonic() < end: app.processEvents()
seen["ok"] = glyph_hash()
strip.health_icon.pixmap().save(base + r"\live-ok.png")

win.state = "fault"
end = time.monotonic() + 0.3
while time.monotonic() < end: app.processEvents()
seen["fault"] = glyph_hash()
strip.health_icon.pixmap().save(base + r"\live-fault.png")
print(seen, "distinct:", len(set(seen.values())))
