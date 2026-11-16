
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r137"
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
print("margins:", lay.contentsMargins().left(), lay.contentsMargins().top(),
      lay.contentsMargins().right(), lay.contentsMargins().bottom())
print("base:", card._base_height, "height:", card.height(),
      "layout hint:", lay.sizeHint().height(), "hint key:", card._height_key)
print("content bottom:", max(lay.itemAt(i).geometry().bottom()
      for i in range(lay.count())))
print("trend h:", card.trend.height(), "min:", card.trend.minimumHeight())
