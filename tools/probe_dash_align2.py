
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r63"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
d = SettingsDialog(default_config(), [])
d.show(); app.processEvents()
strip = d.findChild(type(d).__mro__[0]) if False else None
heads = [w for w in d.findChildren(QLabel) if w.objectName() == "dashColumn"]
row0 = d._dash_rows[0].findChildren(QLabel)
print("header columns:")
for h in heads:
    g = h.geometry()
    print(f"  {h.text()!r:10} x={g.x():4} w={g.width():4} centre={g.x()+g.width()/2:.1f}")
print("row 0 cells:")
for c in row0[1:]:
    g = c.geometry()
    print(f"  {c.text()[:10]!r:12} x={g.x():4} w={g.width():4} centre={g.x()+g.width()/2:.1f}")
