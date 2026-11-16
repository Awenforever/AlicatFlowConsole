
"""Blank under the list card content: measure before the change."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r156"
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
band = card.alert_band
# last content item above the band
items = []
for i in range(lay.count()):
    w = lay.itemAt(i).widget()
    g = lay.itemAt(i).geometry()
    if w is band:
        continue
    items.append((i, g.y() + g.height()))
content_bottom = max(b for _i, b in items)
print(f"card={card.height()} content_bottom={content_bottom} "
      f"blank={card.height() - content_bottom} "
      f"band={band.geometry().top()}+{band.geometry().height()} "
      f"margin_bottom={lay.contentsMargins().bottom()}")
