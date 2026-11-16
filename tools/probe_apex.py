
"""Arc apex y for offset 0 and -3: the dial must move up exactly 3 px."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r165"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import DeviceConfig
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
device = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM", full_scale=500.0,
                      decimals=3, unit_id="A", port_id="COM9", role="fuel")

def apex(offset):
    card = DeviceCard(device, 0, view_mode="grid")
    card.gauge.dial_offset = offset
    card.resize(340, 260); card.set_grid_height(260); card.show()
    for _ in range(6): app.processEvents()
    img = card.gauge.grab().toImage()
    mid = img.width() // 2
    for y in range(img.height()):
        c = img.pixelColor(mid, y)
        if c.alpha() > 30 and c.lightness() < 245:
            return y, img.width(), img.height()
    return None, img.width(), img.height()

print("apex offset 0 :", apex(0))
print("apex offset -3:", apex(-3))
