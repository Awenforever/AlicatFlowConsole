
"""Final look: list card quiet vs alert, grid caption unit."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r143"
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
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
card = next(iter(win.card_board.cards.values()))
print("list card h:", card.height(), "band:", card.alert_band.geometry())
win.card_board.grab().save(base + r"\list-board-quiet.png")
# grid caption in the configured unit
win.cfg.ui_view_mode_manual = True
win._set_view_mode("grid", adjust_width=False)
end = time.monotonic() + 0.5
while time.monotonic() < end: app.processEvents()
gcard = next(iter(win.card_board.cards.values()))
print("grid caption:", gcard.grid_range.text())
gcard.set_unit("mlpm")
for _ in range(3): app.processEvents()
print("after unit mlpm:", gcard.grid_range.text())
win.card_board.grab().save(base + r"\grid-unit-mlpm.png")
