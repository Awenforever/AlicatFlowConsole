
import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.config import default_config
from alicat_console.models import PortConfig
from alicat_console.diagnostics import analyze, propose_port_fix

cfg = default_config()
ports = [
    {"device": "COM3", "description": "USB Serial Port", "vid": 0x0403, "pid": 0x6001, "serial_number": "A1"},
    {"device": "COM7", "description": "USB Serial Port", "vid": 0x0403, "pid": 0x6001, "serial_number": "B2"},
]
print("no snapshots:", [(f.severity, f.title) for f in analyze(cfg, [], ports, connected=False)])

cfg.ports[0].port = "COM9"          # stale
cfg.ports[0].vid = "0403"; cfg.ports[0].pid = "6001"; cfg.ports[0].serial_number = ""
fix = propose_port_fix(cfg.ports[0], ports, {"bus1"})
print("stale fix:", fix)

cfg.ports[0].serial_number = "B2"
fix2 = propose_port_fix(cfg.ports[0], ports, {"bus1"})
print("serial match:", fix2.new_port if fix2 else None)

cfg.ports[0].port = "COM3"
print("healthy port ->", propose_port_fix(cfg.ports[0], ports, {"bus1"}))
