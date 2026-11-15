
"""Auto-repair must actually rewrite the port and ask for a reconnect."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r43"
from PySide6.QtWidgets import QApplication
import alicat_console.ui.diagnostics_dialog as dd
from alicat_console.config import default_config

app = QApplication([])
cfg = default_config()
cfg.ports[0].port = "COM9"
cfg.ports[0].vid = "0403"
cfg.ports[0].pid = "6001"
# one unambiguous USB device on this machine
dd.list_serial_port_info = lambda: [
    {"device": "COM5", "description": "USB Serial Port", "vid": 0x0403,
     "pid": 0x6001, "serial_number": "X9"},
]
calls = {"saved": 0, "restart": 0}
d = dd.DiagnosticsDialog(cfg, lambda: [], None, None,
                         on_restart=lambda: calls.__setitem__("restart", calls["restart"] + 1),
                         on_save_config=lambda: calls.__setitem__("saved", calls["saved"] + 1))
d.show(); app.processEvents()
print("before:", [(f.severity, f.title, f.fix) for f in d._findings])
print("repair enabled:", d.repair_btn.isEnabled())
d.auto_repair()
app.processEvents()
print("after port:", cfg.ports[0].port, "| saved:", calls["saved"], "| restart:", calls["restart"])
print("summary:", d.summary.text())
