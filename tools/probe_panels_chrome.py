
"""Same card chrome on all three panels?"""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r184"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
end = time.monotonic() + 1.2
while time.monotonic() < end: app.processEvents()
table_card = win.condition_header.parentWidget()
log_card = win.log_panel
right = win.main_split.widget(1)
for name, w in (("实验工况表", table_card), ("运行日志", log_card), ("MFC", right)):
    g = w.geometry()
    print(f"{name:8} obj={w.objectName():12} parent={w.parent().objectName() or type(w.parent()).__name__:12} "
          f"x={g.x():4} y={g.y():4} w={g.width():4} h={g.height():4}")
print("left column width == log width:", table_card.width() == log_card.width())
print("gap between the two left cards:", log_card.y() - (table_card.y() + table_card.height()))
