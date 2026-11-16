
"""Every combo popup: transparent corners, translucent (no native shadow)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r70"
from PySide6.QtWidgets import QApplication, QComboBox, QGraphicsDropShadowEffect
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
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"

def audit(dialog, tag, shot_prefix):
    combos = dialog.findChildren(QComboBox)
    print(f"== {tag}: {len(combos)} combos ==")
    bad = 0
    for index, combo in enumerate(combos):
        if not combo.isVisible():
            continue
        combo.showPopup()
        for _ in range(8):
            app.processEvents()
        popup = combo.view().window()
        img = popup.grab().toImage()
        w, h = img.width(), img.height()
        corners = [img.pixelColor(0, 0).alpha(),
                   img.pixelColor(w - 1, 0).alpha(),
                   img.pixelColor(0, h - 1).alpha(),
                   img.pixelColor(w - 1, h - 1).alpha()]
        translucent = popup.testAttribute(Qt.WA_TranslucentBackground)
        shadow_effect = popup.graphicsEffect() is not None
        centre = img.pixelColor(w // 2, h // 2)
        ok = max(corners) == 0 and translucent and not shadow_effect
        if not ok:
            bad += 1
        print(f"  [{index}] {combo.currentText()[:14]!r:18} {w}x{h} "
              f"corners={corners} translucent={translucent} "
              f"effect={shadow_effect} -> {'OK' if ok else 'BAD'}")
        if index < 2:
            popup.grab().save(base + rf"\{shot_prefix}-popup-{index}.png")
        combo.hidePopup()
        for _ in range(4):
            app.processEvents()
    print(f"  bad: {bad}")
    return bad

total = 0
d = DeviceConfigDialog(cfg, cfg.devices[0], None,
                       [("H", "CH4 MFC (sccm)"), ("I", "C2H4 MFC (sccm)")], None)
d.show(); app.processEvents()
total += audit(d, "device dialog", "dev")
d.close(); d.deleteLater()

s = SettingsDialog(cfg, [("H", "CH4 MFC (sccm)")])
s.show(); app.processEvents()
count = 0
for tab_index in range(s.tabs.count()):
    s.tabs.setCurrentIndex(tab_index)
    for _ in range(3):
        app.processEvents()
    count += audit(s, f"settings tab {tab_index}", f"set{tab_index}")
print("TOTAL BAD:", total + count)
