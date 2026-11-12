
import os, sys, time
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "windows")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE, _setup_logging
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

_setup_logging()
app = QApplication(sys.argv[:1])
app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = load_config(None)
w = MainWindow(cfg, demo=True, excel_path=os.environ.get("R22_EXCEL"), read_only=False)
w.resize(1680, 1010); w.show()
out = []
def tick(tag):
    panel = w.log_panel
    rows = [r for r in panel._row_widgets]
    vis = sum(1 for r in rows if r.isVisible())
    geo = panel.view.viewport().size()
    out.append(f"{tag} entries={len(panel.entries)} rows={len(rows)} visible={vis} viewport={geo.width()}x{geo.height()} content_h={panel._content.height()}")
for tag, ms in (("t300", 300), ("t900", 900), ("t1500", 1500), ("t2500", 2500)):
    QTimer.singleShot(ms, lambda t=tag: tick(t))
QTimer.singleShot(3000, lambda: (print("\n".join(out)), w.close(), app.quit()))
app.exec()
