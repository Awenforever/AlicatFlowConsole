
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "view_state.py"
text = p.read_text(encoding="utf-8")

text = text.replace(
    "from ..models import Condition, DeviceConfig, DeviceSnapshot",
    "from ..models import Condition, DeviceConfig, DeviceSnapshot\nfrom ..physics import physics_hint", 1)

old = """    return DeviceViewState(
        device_id=device.id, role=role, role_label=ROLE_LABELS[role],"""
new = """    hint = ""
    if snap.online:
        hint = physics_hint(
            snap.gas or device.gas or "", snap.mass_flow, snap.volumetric_flow,
            snap.pressure, snap.temperature, device.pipe_diameter_mm,
            device.full_scale,
            velocity_mps(snap.volumetric_flow, device.unit,
                         device.pipe_diameter_mm),
        )
    return DeviceViewState(
        device_id=device.id, role=role, role_label=ROLE_LABELS[role],"""
assert old in text, "return anchor"
text = text.replace(old, new, 1)

old2 = """        supply_warning=supply_warning,
    )"""
new2 = """        supply_warning=supply_warning,
        physics_hint=hint,
    )"""
assert old2 in text, "ctor anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("view_state exposes physics_hint")
