
"""Verify a grid tile shows its alarm strip, and that the text is the short form."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-gridalert2"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow

app = QApplication([])
cfg = load_config(None)

def check(mode):
    cfg.ui_view_mode = mode
    w = MainWindow(cfg, demo=True,
                   excel_path=r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\data\实验工况表.xlsx")
    w.resize(1680, 1010); w.show(); app.processEvents()
    if mode == "grid" and getattr(w.view_btn, "mode", "list") != "grid":
        w._on_view_toggle(); app.processEvents()
    w.stop_worker()                      # freeze polling so our text survives
    card = next(iter(w.cards.values()))
    band = card.alert_band
    state = card._state
    card.alert.setText("气体不一致" if card.is_grid else "气体不一致：期望 CH4（列声明/设备设置） / 设备回读 N2")
    card.alert.setVisible(True)
    card._set_alert_extent(1.0)
    for _ in range(25):
        app.processEvents(); time.sleep(0.02)
    b = band.geometry(); a = card.alert.geometry()
    print(f"== {mode}: grid={card.is_grid} card={card.width()}x{card.height()}")
    print(f"   band visible={band.isVisible()} h={b.height()} at ({b.x()},{b.y()})")
    print(f"   alert visible={card.alert.isVisible()} at ({a.x()},{a.y()}) {a.width()}x{a.height()}")
    print(f"   inside card: y_bottom={a.y()+a.height()} <= {card.height()}")
    w.close(); w.deleteLater(); app.processEvents()

check("list")
check("grid")
