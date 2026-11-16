
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r97"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.resize(1680, 1010); win.show()
end = time.monotonic() + 0.8
while time.monotonic() < end: app.processEvents()
s = win.status_strip
names = ("condition_title","condition_meta","pressure_label","mode_label",
         "device_label","hold_label","experiment_label","apply_label",
         "skew_label","poll_label")
print("fonts:")
for n in names:
    w = getattr(s, n)
    f = w.font()
    print(f"  {n:16} px={f.pixelSize():3} family={f.family()!r:22} weight={f.weight()}")
print("gaps:")
pairs = (("health_icon","condition_title"),("pressure_icon","pressure_label"),
         ("mode_icon","mode_label"),("device_icon","device_label"),
         ("hold_icon","hold_label"))
for icon_name, text_name in pairs:
    ic, tx = getattr(s, icon_name), getattr(s, text_name)
    if not ic.isVisible():
        print(f"  {icon_name:14} (hidden)")
        continue
    gap = tx.geometry().x() - (ic.geometry().x() + ic.geometry().width())
    print(f"  {icon_name:14} width={ic.width():2} gap={gap:2}")
print("clipped labels:")
bad = 0
for n in names:
    w = getattr(s, n)
    if not w.isVisible() or not w.text():
        continue
    if w.width() < w.sizeHint().width():
        bad += 1
        print(f"  {n}: width={w.width()} hint={w.sizeHint().width()} text={w.text()[:18]!r}")
print("clipped count:", bad)
