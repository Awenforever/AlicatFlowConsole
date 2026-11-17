
"""Which widget actually paints 内存 now?"""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r177"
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
chip = win.memory_chip
print("chip class:", type(chip).__name__)
print("has caption label:", hasattr(chip, "caption"))
if hasattr(chip, "caption"):
    print("caption font px:", chip.caption.font().pixelSize(),
          "geom:", chip.caption.geometry())
    print("value font px:", chip.value.font().pixelSize(), "text:", chip.value.text())
print("chip size:", chip.width(), chip.height())
print("chip pixmap grab size:", chip.grab().width(), chip.grab().height())
