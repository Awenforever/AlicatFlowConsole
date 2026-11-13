
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-alert3"
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.view_state import build_device_view_state
cfg = load_config(None)
dev = next(d for d in cfg.devices if d.id == "ch4_main")
snap = DeviceSnapshot(device_id=dev.id, unit_id=dev.unit_id)
snap.online = True
snap.mass_flow = 10.0
snap.setpoint = 100.0
snap.gas = "N2"
snap.unit_label = "SCCM"
st = build_device_view_state(dev, snap, 100.0, None, 2.0, settle="")
print("tone", st.status_tone, "alarms", st.alarms, "warning", repr(st.warning_text))
