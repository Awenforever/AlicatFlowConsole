
"""Compare alarm visibility between list and grid cards."""
import os, sys, types
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-alert-home"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow

app = QApplication([])
cfg = load_config(None)
for mode in ("list", "grid"):
    cfg.ui_view_mode = mode
    w = MainWindow(cfg, demo=True,
                   excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
    w.resize(1680, 1010)
    w.show()
    app.processEvents()
    card = next(iter(w.cards.values()))
    print("==", mode, "is_grid", card.is_grid, "card", card.width(), "x", card.height())
    # fabricate a supply-style alarm on the card
    state = card._state
    print("  state alarms:", getattr(state, "alarms", None))
    alert_geo = card.alert.geometry()
    band_geo = card.alert_band.geometry()
    print("  alert visible", card.alert.isVisible(), "geo", alert_geo.x(), alert_geo.y(),
          alert_geo.width(), alert_geo.height())
    print("  band  visible", card.alert_band.isVisible(), "geo", band_geo.x(), band_geo.y(),
          band_geo.width(), band_geo.height())
    inside = card.rect().contains(alert_geo.topLeft())
    print("  alert inside card:", inside)
    w.close()
    w.deleteLater()
    app.processEvents()
