
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "view_state.py"
text = p.read_text(encoding="utf-8")

text = text.replace(
    "from ..physics import physics_hint",
    "from ..physics import flow_unit_pair, physics_hint", 1)

old = """    hint = ""
    if snap.online:
        hint = physics_hint(
            snap.gas or device.gas or "", snap.mass_flow, snap.volumetric_flow,
            snap.pressure, snap.temperature, device.pipe_diameter_mm,
            device.full_scale,
            velocity_mps(snap.volumetric_flow, device.unit,
                         device.pipe_diameter_mm),
        )"""
new = """    hint = ""
    if snap.online:
        table = getattr(snap, "data_table", None) or {}
        volumetric_entry = (table.get("volumetric") or table.get("volu flow")
                            or {})
        mass_entry = (table.get("mass") or table.get("mass flow") or {})
        pair = flow_unit_pair(
            mass_entry.get("unit", "") or device.unit,
            volumetric_entry.get("unit", ""),
        )
        hint = physics_hint(
            snap.gas or device.gas or "", snap.mass_flow, snap.volumetric_flow,
            snap.pressure, snap.temperature, device.pipe_diameter_mm,
            device.full_scale,
            velocity_mps(snap.volumetric_flow, device.unit,
                         device.pipe_diameter_mm),
            unit_pair=pair,
        )"""
assert old in text, "hint anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("view_state passes the unit pair")
