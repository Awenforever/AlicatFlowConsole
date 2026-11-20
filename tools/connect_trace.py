"""Trace the connect exception introduced by the counts change."""
import sys, traceback
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.config import load_config
from alicat_console.bus import AlicatBus
from alicat_console.engine import Engine

cfg = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
print("devices:", [(d.unit_id, d.setpoint_mode, d.full_scale) for d in cfg.devices])
bus = AlicatBus(cfg, read_only=False)
engine = Engine(cfg, bus, log_cb=lambda level, msg: print("LOG", level, msg))
try:
    result = engine.connect()
    print("connected:", result)
except Exception:
    traceback.print_exc()
