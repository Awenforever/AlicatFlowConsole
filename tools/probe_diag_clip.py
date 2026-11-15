
"""Check every cell and header fits at both supported sizes."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r50"
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontMetrics
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
cfg = default_config()

def snaps():
    out = []
    for i, d in enumerate(cfg.devices):
        s = DeviceSnapshot(device_id=d.id, unit_id=d.unit_id)
        s.online = True; s.gas = d.gas
        s.mass_flow = 100.8 + i; s.setpoint = 100.0 + i
        s.latency_ms = 40 + i; s.status = ["OK"]
        out.append(s)
    return out

for width, height in ((1180, 720), (900, 600)):
    d = DiagnosticsDialog(cfg, snaps, None)
    d.resize(width, height); d.show()
    for _ in range(4): app.processEvents()
    d.tabs.setCurrentIndex(1)
    for _ in range(6): app.processEvents()
    t = d.device_table
    metrics = QFontMetrics(t.font())
    problems = []
    for col in range(t.columnCount()):
        head = t.horizontalHeaderItem(col)
        need = metrics.horizontalAdvance(head.text()) + 18
        if need > t.columnWidth(col):
            problems.append(("head", head.text(), t.columnWidth(col), need))
    for row in range(t.rowCount()):
        for col in range(t.columnCount()):
            item = t.item(row, col)
            if item is None: continue
            need = metrics.horizontalAdvance(item.text()) + 14
            if need > t.columnWidth(col):
                problems.append((row, col, item.text(), t.columnWidth(col), need))
    print(f"{width}x{height}: problems={problems}")
    d.close(); d.deleteLater()
