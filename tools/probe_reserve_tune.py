
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r146"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1500, 950); win.show()
end = time.monotonic() + 1.0
while time.monotonic() < end: app.processEvents()
card = next(iter(win.card_board.cards.values()))
lay = card.layout()

def measure(reserve, bottom):
    card.ALERT_RESERVE = reserve
    lay.setContentsMargins(11, 16, 11, bottom)
    card._height_key = None
    # emulate the real formula: floor 116, hint includes the band
    hint = lay.sizeHint().height()
    card._base_height = max(116, hint)
    card._set_alert_extent(0.0)
    for _ in range(3): app.processEvents()
    lay.activate()
    band = card.alert_band.geometry()
    return card._base_height, card.trend.height(), band.top(), band.height()

for reserve in (16, 18, 20):
    for bottom in (8, 10, 12, 14, 18):
        h, trend, top, bh = measure(reserve, bottom)
        print(f"reserve={reserve:2} bottom={bottom:2} -> card={h} trend={trend} "
              f"band={top}+{bh} (bottom gap {h - (top+bh)})")
