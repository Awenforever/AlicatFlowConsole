
"""Why does a grid tile's alert never show?  Inspect ownership and geometry."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-gridalert"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow

app = QApplication([])
cfg = load_config(None)
w = MainWindow(cfg, demo=True,
               excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
w.resize(1680, 1010)
w.show()
app.processEvents()
if getattr(w.view_btn, "mode", "list") != "grid":
    w._on_view_toggle()
app.processEvents()
card = next(iter(w.cards.values()))
band = card.alert_band
print("is_grid:", card.is_grid, "card:", card.width(), "x", card.height())
print("band parent is card:", band.parentWidget() is card)
lay = card.layout()
print("card layout:", type(lay).__name__)
owner = None
for i in range(lay.count()):
    it = lay.itemAt(i)
    if it and it.widget() is band:
        owner = i
print("band is a layout item at index:", owner)
print("alert parent:", card.alert.parentWidget() is band)
print("scale_frame:", card._scale_frame.geometry().x(), card._scale_frame.geometry().y(),
      card._scale_frame.width(), card._scale_frame.height())
print("frame bottom:", card._scale_frame.geometry().bottom())
# force the alert on, exactly the way update_snapshot does
card.alert.setText("气体不一致：期望 CH4 · 设备回读 N2")
card.alert.setVisible(True)
card._set_alert_extent(1.0)
for _ in range(20):
    app.processEvents(); time.sleep(0.02)
b = band.geometry(); a = card.alert.geometry()
print("after force: band visible", band.isVisible(), "geo", b.x(), b.y(), b.width(), b.height())
print("after force: alert visible", card.alert.isVisible(), "geo", a.x(), a.y(), a.width(), a.height())
print("alert text:", repr(card.alert.text()))
