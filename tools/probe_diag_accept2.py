
"""Re-run the auditor's scenarios against the fixed build."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r44"
from PySide6.QtWidgets import QApplication, QPushButton
import alicat_console.ui.diagnostics_dialog as dd
from alicat_console.config import default_config
from alicat_console.models import PortConfig

app = QApplication([])

def build(cfg, ports, **kw):
    dd.list_serial_port_info = lambda: ports
    calls = {"save": 0, "restart": 0}
    d = dd.DiagnosticsDialog(
        cfg, lambda: [], None, None,
        on_restart=lambda: calls.__setitem__("restart", calls["restart"] + 1),
        on_save_config=lambda: calls.__setitem__("save", calls["save"] + 1), **kw)
    d.show(); app.processEvents()
    return d, calls

def click(d, label):
    for b in d.findChildren(QPushButton):
        if b.text() == label:
            b.click(); app.processEvents(); return True
    return False

# D1: multi-match choice
cfg = default_config(); cfg.ports[0].port = "COM9"
cfg.ports[0].vid = "0403"; cfg.ports[0].pid = "6001"
ports = [{"device": "COM3", "description": "USB", "vid": 0x0403, "pid": 0x6001, "serial_number": "A1"},
         {"device": "COM7", "description": "USB", "vid": 0x0403, "pid": 0x6001, "serial_number": "B2"}]
d, calls = build(cfg, ports)
print("D1 clicking 改用:", click(d, "改用"), "| port:", cfg.ports[0].port,
      "| save:", calls["save"], "restart:", calls["restart"])

# D2: unique per-card fix must reconnect
cfg = default_config(); cfg.ports[0].port = "COM9"
cfg.ports[0].vid = "0403"; cfg.ports[0].pid = "6001"; cfg.ports[0].serial_number = "A1"
d, calls = build(cfg, ports)
print("D2 clicking 改用 COM3:", click(d, "改用 COM3"), "| port:", cfg.ports[0].port,
      "| save:", calls["save"], "restart:", calls["restart"])

# D3: claimed match -> no unrelated port offered
cfg = default_config(); cfg.ports[0].port = "COM9"
cfg.ports[0].vid = "0403"; cfg.ports[0].pid = "6001"; cfg.ports[0].serial_number = "B2"
cfg.ports.append(PortConfig(id="bus2", port="COM7"))
d, calls = build(cfg, ports)
issue = [f for f in d._findings if "端口不存在" in f.title][0]
print("D3 fix:", issue.fix, "| candidates:", issue.data["port_fix"].candidates)

# D4: no ports enumerated
cfg = default_config(); cfg.ports[0].port = "COM9"
d, calls = build(cfg, [])
print("D4 empty enumeration ->", [f.title for f in d._findings if "端口不存在" in f.title])

# D8: read-only surfaced
cfg = default_config()
d, calls = build(cfg, [], read_only=True)
print("D8 read-only finding:", [f.title for f in d._findings if "只读" in f.title])
