
"""Search box closes on an outside press that lands on a focus-less widget."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r86"
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.log_panel import LogPanel

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)

class Host(QWidget):
    def __init__(self):
        super().__init__()
        self.panel = LogPanel(self)
        self.panel.setGeometry(10, 10, 520, 320)
        self.resize(560, 360)

host = Host(); host.show()
for _ in range(6): app.processEvents()

panel = host.panel
for i in range(5):
    panel.append("INFO", f"line {i}", "19:00:00")
for _ in range(4): app.processEvents()

panel._open_search()
for _ in range(4): app.processEvents()
print("after open:", panel.search.isVisible(), "focus:", panel.search.hasFocus())

# press on the log area (a row label — cannot take focus)
QTest.mouseClick(panel.log_view.viewport(), Qt.LeftButton, pos=QPoint(30, 40))
for _ in range(6): app.processEvents()
print("after outside press on log rows:", panel.search.isVisible())

panel._open_search()
for _ in range(4): app.processEvents()
QTest.mouseClick(panel, Qt.LeftButton, pos=QPoint(500, 300))
for _ in range(6): app.processEvents()
print("after press on panel background:", panel.search.isVisible())

panel._open_search()
for _ in range(4): app.processEvents()
QTest.mouseClick(panel.search, Qt.LeftButton, pos=QPoint(10, 10))
for _ in range(4): app.processEvents()
print("after press INSIDE search (must stay):", panel.search.isVisible())
