
"""Toggle + first-open sizing for every combo, including the mapping table."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r83"
from PySide6.QtWidgets import QApplication, QComboBox
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.config import default_config

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)
cfg = default_config()

def settle(seconds=0.3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()

s = SettingsDialog(cfg, [("H", "CH4 MFC (sccm)"), ("I", "C2H4 MFC (sccm)")])
s.show(); settle()
s.tabs.setCurrentIndex(1); settle()

combos = [c for c in s.findChildren(QComboBox) if c.isVisible()]
print("visible combos on Excel tab:", len(combos))
for combo in combos:
    sizes = []
    for attempt in range(3):
        QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(10, combo.height() // 2))
        settle(0.35)
        sizes.append((combo.view().isVisible(), combo.view().window().height()))
    print(f"  {combo.currentText()[:14]!r:18} -> {sizes}")
