
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r131"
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
card.alert.setText("气体与来源列不一致")
card._set_alert_extent(1.0)
for _ in range(6): app.processEvents()
a = card.alert
print("alert parent:", type(a.parent()).__name__, a.parent().objectName() or "-")
print("alert visible:", a.isVisible(), "geom:", a.geometry(), "text:", repr(a.text()))
print("band geom:", card.alert_band.geometry())
