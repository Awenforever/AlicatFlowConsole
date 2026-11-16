
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r110"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1700, 940); win.show()
end = time.monotonic() + 0.9
while time.monotonic() < end: app.processEvents()
win.cfg.ui_view_mode_manual = True
win._set_view_mode("grid", adjust_width=False)
end = time.monotonic() + 0.5
while time.monotonic() < end: app.processEvents()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
for tag, sizes in (("narrow", [1150, 470]), ("wide", [800, 830])):
    win.main_split.setSizes(sizes)
    end = time.monotonic() + 0.5
    while time.monotonic() < end: app.processEvents()
    board = win.card_board
    card = next(iter(board.cards.values()))
    board.grab().save(base + rf"\grid-{tag}.png")
    print(tag, "board", board.width(), "card", card.width(), card.height(),
          "scale", round(card._ui_scale, 2), "gauge", card.gauge.width(),
          card.gauge.height())
