
"""Every combo in every window: open -> close -> open, same popup height."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r84"
from PySide6.QtWidgets import QApplication, QComboBox
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import DeviceConfigDialog
from alicat_console.ui.dialogs import SettingsDialog
from alicat_console.config import default_config

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)
cfg = default_config()

def settle(seconds=0.3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()

def probe(combo):
    heights = []
    states = []
    for _ in range(3):
        QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(8, combo.height() // 2))
        settle(0.35)
        states.append(combo.view().isVisible())
        heights.append(combo.view().window().height() if states[-1] else None)
    return states, heights

bad = 0
def run(dialog, tag):
    global bad
    for combo in dialog.findChildren(QComboBox):
        if not combo.isVisible() or combo.count() == 0:
            continue
        states, heights = probe(combo)
        opened = states[0]
        closed = not states[1]
        reopened = states[2]
        same_height = heights[0] == heights[2]
        ok = opened and closed and reopened and same_height
        if not ok:
            bad += 1
        print(f"  {tag:9} {combo.currentText()[:12]!r:16} states={states} "
              f"heights={heights} -> {'OK' if ok else 'BAD'}")

d = DeviceConfigDialog(cfg, cfg.devices[0], None,
                       [("H", "CH4 MFC (sccm)"), ("I", "C2H4 MFC (sccm)")], None)
d.show(); settle()
run(d, "device")
d.close(); d.deleteLater()

s = SettingsDialog(cfg, [("H", "CH4 MFC (sccm)"), ("I", "C2H4 MFC (sccm)")])
s.show(); settle()
for tab in range(s.tabs.count()):
    s.tabs.setCurrentIndex(tab); settle()
    run(s, f"set-tab{tab}")
print("BAD:", bad)
