
"""Three sibling panels: parent chain and geometry."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r182"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
end = time.monotonic() + 1.5
while time.monotonic() < end: app.processEvents()

table_card = win.condition_header.parentWidget()
log_card = win.log_panel
right_card = win.card_scroll.parentWidget() if hasattr(win, "card_scroll") else None
print("table card:", type(table_card).__name__, table_card.objectName())
print("log card  :", type(log_card).__name__, log_card.objectName(),
      "parent:", type(log_card.parent()).__name__, log_card.parent().objectName())
print("log card is child of splitter:", log_card.parent() is win.left_split)
print("table card is child of splitter:", table_card.parent() is win.left_split)
print("split children:", win.left_split.count())
for i in range(win.left_split.count()):
    w = win.left_split.widget(i)
    print(f"  [{i}] {type(w).__name__:12} {w.objectName():14} h={w.height()} y={w.y()}")
print("log card geometry:", log_card.geometry())
born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
shot = win.grab()
shot.save(born + r"\layout-three-panels.png")
print("shot:", shot.width(), shot.height())
