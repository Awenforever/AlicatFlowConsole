
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r125"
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
chip = win.memory_chip
holder = chip.parentWidget()
print("holder margins:", holder.layout().contentsMargins().left(),
      holder.layout().contentsMargins().top())
print("holder x", holder.x(), "w", holder.width(), "chip x", chip.x(), "chip w", chip.width())
print("holder layout spacing:", holder.layout().spacing(), "count:", holder.layout().count())
w0 = holder.layout().itemAt(0).widget()
print("item0:", type(w0).__name__, w0.objectName(), w0.geometry())
