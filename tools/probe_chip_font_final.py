
"""The memory chip must use the footer's own QLabel styling."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r180"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow, MemoryChip

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.show()
import time
end = time.monotonic() + 1.0
while time.monotonic() < end: app.processEvents()
chip = win.memory_chip
print("caption is a QLabel:", isinstance(chip.caption, QLabel))
print("caption object:", chip.caption.objectName(), "font px:", chip.caption.font().pixelSize())
print("value  object:", chip.value.objectName(), "font px:", chip.value.font().pixelSize())
print("poll   font px:", win.status_strip.poll_label.font().pixelSize())
print("family equal:", chip.caption.font().family() == win.status_strip.poll_label.font().family())
print("value text:", chip.value.text(), "chip width:", chip.width(),
      "hint:", chip.sizeHint().width())
