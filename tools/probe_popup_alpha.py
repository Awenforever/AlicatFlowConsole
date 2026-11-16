
"""Corner transparency of a combo popup, measured on the rendered grab."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r68"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.ui.theme import install_popup_rounding
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.device_dialog import FlatCombo

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font()
app.setStyleSheet(APP_STYLE); install_popup_rounding(app)

combo = FlatCombo(); combo.addItems(["A", "B", "C", "D"]); combo.resize(180, 30)
combo.show(); app.processEvents(); combo.showPopup()
for _ in range(10): app.processEvents()
popup = combo.view().window()
view = combo.view()
print("popup class:", type(popup).__name__, "size:", popup.width(), popup.height())
print("marked:", getattr(popup, "_round_mask", False),
      "| translucent:", popup.testAttribute(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.WA_TranslucentBackground))
img = popup.grab().toImage()
base = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
img.save(base + r"\popup-alpha.png")
w, h = img.width(), img.height()
for label, (x, y) in (("tl", (0, 0)), ("tr", (w - 1, 0)), ("bl", (0, h - 1)),
                      ("br", (w - 1, h - 1)), ("centre", (w // 2, h // 2)),
                      ("edge-mid", (0, h // 2))):
    c = img.pixelColor(x, y)
    print(f"{label:9} {c.name()} alpha={c.alpha()}")
