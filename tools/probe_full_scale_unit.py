
"""Does the grid full-scale label follow a unit change?"""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r136"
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
win.cfg.ui_view_mode_manual = True
win._set_view_mode("grid", adjust_width=False)
end = time.monotonic() + 0.4
while time.monotonic() < end: app.processEvents()
card = next(iter(win.card_board.cards.values()))
print("before:", card.grid_range.text(), "| gauge unit:", card.gauge.unit,
      "| setpoint unit:", card.grid_setpoint_unit.text())
card.set_unit("mlpm")
for _ in range(3): app.processEvents()
print("after set_unit('mlpm'):", card.grid_range.text(), "| gauge unit:", card.gauge.unit,
      "| setpoint unit:", card.grid_setpoint_unit.text())
card.set_unit("SCCM")
for _ in range(3): app.processEvents()
print("after set_unit('SCCM'):", card.grid_range.text(), "| gauge:", card.gauge.unit,
      "| setpoint:", card.grid_setpoint_unit.text())
