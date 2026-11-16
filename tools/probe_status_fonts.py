
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r85"
from PySide6.QtWidgets import QApplication, QLabel
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=True,
    excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
win.resize(1680, 1010); win.show()
for _ in range(20): app.processEvents()
strip = win.status_strip
print("strip fonts:")
for name in ("condition_title", "pressure_label", "mode_label", "device_label",
             "hold_label", "experiment_label", "apply_label", "skew_label", "poll_label"):
    w = getattr(strip, name, None)
    if w is None: continue
    f = w.font()
    print(f"  {name:16} px={f.pixelSize():3} pt={f.pointSizeF():5} family={f.family()!r:22} "
          f"weight={f.weight()}")
icon = strip.hold_icon
geo_i = icon.geometry()
geo_t = strip.hold_label.geometry()
print("clock icon:", geo_i.x(), geo_i.width(), "| label x:", geo_t.x(),
      "| gap:", geo_t.x() - (geo_i.x() + geo_i.width()))
for other in ("pressure_icon", "mode_icon", "device_icon", "health_icon"):
    ic = getattr(strip, other)
    partner = {"pressure_icon": "pressure_label", "mode_icon": "mode_label",
               "device_icon": "device_label", "health_icon": "condition_title"}[other]
    lab = getattr(strip, partner)
    print(f"  {other:14} width={ic.width():2} gap_to_{partner}="
          f"{lab.geometry().x() - (ic.geometry().x() + ic.width())}")
