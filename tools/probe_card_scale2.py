
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console".replace("\\\\","\\"))
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r108"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1300, 900); win.show()
end = time.monotonic() + 0.8
while time.monotonic() < end: app.processEvents()
win._on_view_toggle()
end = time.monotonic() + 0.4
while time.monotonic() < end: app.processEvents()
print("mode:", win.card_board.mode)
for width in (1200, 1400, 1650):
    win.resize(width, 900)
    end = time.monotonic() + 0.35
    while time.monotonic() < end: app.processEvents()
    board = win.card_board
    card = next(iter(board.cards.values()))
    g = card.gauge
    print(f"win={width:5} board={board.width():4} cols={board._grid_cols} "
          f"card={card.width():3}x{card.height():3} scale={card._ui_scale:.2f} "
          f"gauge={g.width()}x{g.height()} stroke~{round((9 if g.width()<250 else 10)*g.scale)} "
          f"slot={card._right_slot.width()} sp_h={card.setpoint_box.height()}")
