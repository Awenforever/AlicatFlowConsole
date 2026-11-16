
"""Click opens, second click closes, third opens again - for every combo."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r71"
from PySide6.QtWidgets import QApplication, QComboBox
from PySide6.QtCore import Qt
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import DeviceConfigDialog
from alicat_console.ui.dialogs import SettingsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)
cfg = default_config()

def pump(n=6):
    for _ in range(n):
        app.processEvents()

def toggle_test(combo):
    (combo.lineEdit() or combo).event(None) if False else None
    combo._toggle_popup(); pump()
    first = combo.view().isVisible()
    combo._toggle_popup(); pump()
    second = combo.view().isVisible()
    combo._toggle_popup(); pump()
    third = combo.view().isVisible()
    if third:
        combo.hidePopup(); pump()
    return first, second, third

def corner_test(combo):
    combo._toggle_popup(); pump()
    popup = combo.view().window()
    img = popup.grab().toImage()
    w, h = img.width(), img.height()
    corners = [img.pixelColor(0, 0).alpha(), img.pixelColor(w - 1, 0).alpha(),
               img.pixelColor(0, h - 1).alpha(),
               img.pixelColor(w - 1, h - 1).alpha()]
    combo._toggle_popup(); pump()
    return max(corners), popup.testAttribute(Qt.WA_TranslucentBackground)

bad = 0
def run(dialog, tag):
    global bad
    for combo in dialog.findChildren(QComboBox):
        if not combo.isVisible():
            continue
        first, second, third = toggle_test(combo)
        corner, translucent = corner_test(combo)
        ok = first and not second and third and corner == 0 and translucent
        if not ok:
            bad += 1
        print(f"  {tag:8} {combo.currentText()[:12]!r:16} "
              f"open={first} close={not second} reopen={third} "
              f"corner_alpha={corner} translucent={translucent} "
              f"-> {'OK' if ok else 'BAD'}")

d = DeviceConfigDialog(cfg, cfg.devices[0], None,
                       [("H", "CH4 MFC (sccm)")], None)
d.show(); pump()
run(d, "device")
d.close(); d.deleteLater()

s = SettingsDialog(cfg, [("H", "CH4 MFC (sccm)")])
s.show(); pump()
for tab in range(s.tabs.count()):
    s.tabs.setCurrentIndex(tab); pump()
    run(s, f"tab{tab}")
print("BAD:", bad)
