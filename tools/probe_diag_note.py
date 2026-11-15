
"""Port-tab note must reflect every missing-COM finding."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r52"
from PySide6.QtWidgets import QApplication
import alicat_console.ui.diagnostics_dialog as dd
from alicat_console.config import default_config
from alicat_console.models import PortConfig

app = QApplication([])
ports = [
    {"device": "COM3", "description": "USB", "vid": 0x0403, "pid": 0x6001, "serial_number": "A1"},
    {"device": "COM7", "description": "USB", "vid": 0x0403, "pid": 0x6001, "serial_number": "B2"},
]

def build(cfg, listing):
    if listing is None:
        dd.list_serial_port_info = lambda: (_ for _ in ()).throw(OSError("boom"))
        shown = None
    else:
        dd.list_serial_port_info = lambda: listing
        shown = listing
    d = dd.DiagnosticsDialog(cfg, lambda: [], None, None)
    d.show(); app.processEvents()
    d.tabs.setCurrentIndex(2); app.processEvents()
    return d

# claimed match -> fix is open_settings, note must still count it
cfg = default_config(); cfg.ports[0].port = "COM9"
cfg.ports[0].vid = "0403"; cfg.ports[0].pid = "6001"; cfg.ports[0].serial_number = "B2"
cfg.ports.append(PortConfig(id="bus2", port="COM7"))
d = build(cfg, ports)
print("claimed ->", d.port_note.text())

# unambiguous -> one-click wording
cfg = default_config(); cfg.ports[0].port = "COM9"
cfg.ports[0].vid = "0403"; cfg.ports[0].pid = "6001"; cfg.ports[0].serial_number = "A1"
d = build(cfg, ports)
print("auto ->", d.port_note.text())

# enumeration failure
cfg = default_config(); cfg.ports[0].port = "COM9"
d = build(cfg, None)
print("failure ->", d.port_note.text())

# healthy machine, nothing stale
cfg = default_config()
d = build(cfg, ports)
print("healthy ->", d.port_note.text())
