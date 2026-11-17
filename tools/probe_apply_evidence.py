
import os, sys, tempfile
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r189"
import csv
from alicat_console.config import default_config
from alicat_console.engine import Engine
from alicat_console.models import Condition
from alicat_console.session import SessionLogger
from alicat_console.simulator import SimulatorBus

cfg = default_config()
cfg.devices[0].enabled = True
cfg.devices[0].unit_id = "A"
cfg.devices[0].full_scale = 500.0
for d in cfg.devices[1:]:
    d.enabled = False
cfg.excel.mappings = []
session = SessionLogger(tempfile.mkdtemp(prefix="alicat-apply-log-"))
engine = Engine(cfg, SimulatorBus([cfg.devices[0]]), log_cb=lambda l, m: None)
res0 = engine.connect()
print("connected:", res0.connected, res0.message[:40])
cond = Condition(index=0, condition_id="c1", sheet="101.325kPa", pressure_kpa=101.325,
                 mixture="N2 3:1", sequence="1", source_row=2, block_index=0,
                 raw={}, targets={cfg.devices[0].id: 100.0},
                 source_values={"H": 100.0})
res = engine.apply_condition(cond)
print("apply success:", res.success, "| entries:", len(res.entries))
for e in res.entries:
    print("  command=", repr(e.command), "frame=", repr(e.frame), "readback=", e.readback)
session.apply_result(res)
session.close()
path = session.dir / "apply_log.csv"
rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
print("csv columns:", list(rows[0].keys()))
print("csv row:", {k: rows[0][k] for k in ("device_id", "target", "readback", "command", "frame")})
