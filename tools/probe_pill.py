
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r96"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1680, 1010); win.show()
end = time.monotonic() + 0.6
while time.monotonic() < end: app.processEvents()
s = win.status_strip
pill = s.safety_pill
print("safety pill visible:", pill.isVisible(), "width:", pill.width(),
      "max:", pill.maximumWidth(), "hint:", pill.sizeHint().width())
row = s.layout()
print("row sizeHint:", row.sizeHint().width(), "actual strip:", s.width())
before = s.condition_title.width()
pill.setMaximumWidth(0)
for _ in range(6): app.processEvents()
print("condition_title before/after collapsing pill:", before, s.condition_title.width(),
      "hint:", s.condition_title.sizeHint().width())
