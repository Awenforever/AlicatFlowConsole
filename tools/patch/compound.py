
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "view_state.py"
text = p.read_text(encoding="utf-8")

text = text.replace(
    "from ..physics import flow_unit_pair, physics_hint",
    "from ..physics import (flow_unit_pair, noise_pct, physics_hint,\n"
    "                       workpoint_pct)", 1)

old = """def build_device_view_state(device: DeviceConfig,
                            snap: DeviceSnapshot | None,
                            target: float | None = None,
                            supply_warning=None,
                            tolerance_pct: float = 2.0,
                            settle: str = "") -> DeviceViewState:"""
new = """# A reading this far off mid-range is worth mentioning once, quietly.
WORKPOINT_LOW_PCT = 5.0
WORKPOINT_HIGH_PCT = 95.0
NOISE_WARN_PCT = 1.0


def build_device_view_state(device: DeviceConfig,
                            snap: DeviceSnapshot | None,
                            target: float | None = None,
                            supply_warning=None,
                            tolerance_pct: float = 2.0,
                            settle: str = "",
                            recent: list[float] | None = None) -> DeviceViewState:"""
assert old in text, "build signature anchor"
text = text.replace(old, new, 1)

old2 = """    hint = ""
    if snap.online:"""
new2 = """    warnings: list[str] = []
    hint = ""
    if snap.online:
        # Two readings decide whether a number can be trusted at all: where it
        # sits in the range, and how much it wobbles.  Both stay silent while
        # they are fine, so the strip is not permanently occupied.
        point = workpoint_pct(snap.mass_flow, device.full_scale)
        flowing = point is not None and point > 0.05
        if flowing and point < WORKPOINT_LOW_PCT:
            warnings.append(f"工作点 {point:.0f}%FS 偏低")
        elif flowing and point > WORKPOINT_HIGH_PCT:
            warnings.append(f"工作点 {point:.0f}%FS 偏高")
        spread = noise_pct(recent or [], device.full_scale)
        if flowing and spread is not None and spread > NOISE_WARN_PCT:
            warnings.append(f"波动 ±{spread:.1f}%FS")
        if flowing and device.pipe_diameter_mm <= 0:
            # The bore cannot be guessed; without it velocity, Reynolds and
            # Mach are simply unavailable.
            warnings.append("需填管径")
    if snap.online:"""
assert old2 in text, "hint block anchor"
text = text.replace(old2, new2, 1)

old3 = """    return DeviceViewState(
        device_id=device.id, role=role, role_label=ROLE_LABELS[role],"""
new3 = """    if warnings:
        # Warnings outrank the running-point note: they change what the reading
        # means, the note only describes it.
        hint = " · ".join(warnings + ([hint] if hint else []))
    return DeviceViewState(
        device_id=device.id, role=role, role_label=ROLE_LABELS[role],"""
assert old3 in text, "return anchor"
text = text.replace(old3, new3, 1)

old4 = """        physics_hint=hint,
        physics_warning=hint_warning,
    )"""
new4 = """        physics_hint=hint,
        physics_warning=bool(warnings) or hint_warning,
    )"""
assert old4 in text, "ctor anchor"
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")
print("view_state builds the compound info line")
