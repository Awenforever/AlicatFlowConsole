"""Render the scan dialog offscreen to check centring, header alignment and hint."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = os.path.join(ROOT, "runtime", "scan-" + time.strftime("%H%M%S"))
os.makedirs(os.environ["ALICAT_FLOW_CONSOLE_HOME"], exist_ok=True)
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.ui.dialogs import DeviceScanDialog

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(APP_STYLE)
cfg = load_config(os.path.join(ROOT, "config.rig.json"))
dialog = DeviceScanDialog(cfg, demo=True)
dialog.show()
for _ in range(30):
    app.processEvents()
    QTest.qWait(60)
print("rows:", dialog.table.rowCount())
if dialog.table.rowCount():
    header_pos = dialog.header_check.pos() if hasattr(dialog, "header_check") else None
    cell = dialog.table.cellWidget(0, 0)
    box = dialog._row_checks[0].pos() if dialog._row_checks else None
    print("header_check pos:", header_pos, "row box pos:", box)
    print("hint:", dialog.findChildren(type(dialog.title))[0].text()[:40] if False else "")
out = os.path.join(ROOT, "runtime", "scan-dialog.png")
print("saved:", dialog.grab().save(out))
