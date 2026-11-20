import os, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.models import DeviceConfig, DeviceSnapshot
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
device = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM", full_scale=500.0,
                      decimals=2, unit_id="A", port_id="COM1", role="fuel")
card = DeviceCard(device, 0, view_mode="list")
card.resize(330, 260)
for value in (0.0, -0.3, -1.1, 0.0):
    snap = DeviceSnapshot(device_id="d1", unit_id="A", online=True, setpoint=0.0,
                          mass_flow=value, gas="CH4")
    card.update_snapshot(snap, 0.0)
    st = card._state
    print(f"value={value:6.2f} tone={st.status_tone:5} flow={st.flow_state:8} "
          f"spike={getattr(card, '_spike_shown', None)} neg={getattr(card, '_was_negative', None)} "
          f"color={getattr(card, '_actual_color', None)}")
