
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r100"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()
s = SettingsDialog(cfg, [("H", "CH4")])
s.show()
end = time.monotonic() + 0.5
while time.monotonic() < end: app.processEvents()
centred = []
for row in range(s.port_table.rowCount()):
    for column in range(s.port_table.columnCount()):
        item = s.port_table.item(row, column)
        if item is not None and (item.textAlignment() & Qt.AlignHCenter):
            centred.append((row, column))
total = s.port_table.rowCount() * s.port_table.columnCount()
print("port table cells centred:", len(centred), "of", total)
s.close()

win = MainWindow(default_config(), demo=False)
win.show()
end = time.monotonic() + 0.5
while time.monotonic() < end: app.processEvents()
print("excel table tooltip:", repr(win.table.toolTip()))
