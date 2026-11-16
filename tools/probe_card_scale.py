
"""Grid cards: measured interior scale at two widths + no blank flip."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r107"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1600, 950); win.show()
end = time.monotonic() + 0.8
while time.monotonic() < end: app.processEvents()
win._on_view_toggle()
end = time.monotonic() + 0.4
while time.monotonic() < end: app.processEvents()

board = win.card_board
for target in (500, 700, 900):
    board.resize(target, board.height())
    for _ in range(6): app.processEvents()
    card = next(iter(board.cards.values()))
    s = getattr(card, "_ui_scale", None)
    gauge = card.gauge
    print(f"board={target:4} cell_scale={s:.3f} gauge_scale={gauge.scale:.3f} "
          f"stroke_px~{round((9 if gauge.width()<250 else 10)*gauge.scale)} "
          f"right_slot={card._right_slot.width()} "
          f"sp_box_h={card.setpoint_box.height()} "
          f"scale_h={card._scale_frame.height()}")
