import sys, tempfile, os
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.session import SessionLogger
from alicat_console.bus import AlicatBus
from alicat_console.config import load_config
import alicat_console.bus as busmod

tmp = Path(tempfile.mkdtemp())
session = SessionLogger(tmp)
session.raw('bus_meters', 'TX', 'A')
session.raw('bus_meters', 'RX', 'A +014.81 +018.20 +00.000 +00.000 00.000     He')
raw_text = (tmp / 'raw_serial.log').read_text(encoding='utf-8', errors='replace')
print('lines in raw log:', len(raw_text.strip().splitlines()))
print(raw_text.strip().splitlines()[0][:80])

# Now check the sink closure the bus builds.
captured = []
class FakeTransport:
    def __init__(self, port_cfg, raw_logger, read_only=False):
        self.raw_logger = raw_logger
    def open(self): pass
    def close(self): pass
busmod.SerialTransport = FakeTransport
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / 'config.rig.json')
bus = AlicatBus(cfg, raw_logger=lambda pid, d, t: captured.append((pid, d, t)))
bus.connect()
for pid, tr in bus.transports.items():
    tr.raw_logger('TX', 'A')
print('sink calls:', len(captured), captured[:1])
session.close()
