
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# view_state exposes the gauge string for the card
p = root / "alicat_console" / "ui" / "view_state.py"
text = p.read_text(encoding="utf-8")
text = text.replace(
    "from ..physics import (flow_unit_pair, noise_pct, physics_hint,\n"
    "                       workpoint_pct)",
    "from ..physics import (flow_unit_pair, noise_pct, physics_hint,\n"
    "                       workpoint_pct)\n"
    "from ..units import format_gauge, format_pressure", 1)

old = """        chemistry = None"""
if old not in text:
    old = None

anchor = """    if warnings:
        # Warnings outrank the running-point note:"""
new = """    gauge_text = format_gauge(snap.pressure, snap.gauge_zero)
    absolute_text = format_pressure(snap.pressure, "kPa")
    if warnings:
        # Warnings outrank the running-point note:"""
assert anchor in text, "warnings anchor"
text = text.replace(anchor, new, 1)

old2 = """        physics_hint=hint,
        physics_warning=bool(warnings) or hint_warning,
    )"""
new2 = """        physics_hint=hint,
        physics_warning=bool(warnings) or hint_warning,
        gauge_text=gauge_text,
        absolute_text=absolute_text,
    )"""
assert old2 in text, "ctor anchor"
text = text.replace(old2, new2, 1)

old3 = """    # True when the strip carries a problem, not just information.
    physics_warning: bool = False"""
new3 = """    # True when the strip carries a problem, not just information.
    physics_warning: bool = False
    # Gauge pressure (kPa, against the captured zero) and the absolute reading
    # that goes in the tooltip.
    gauge_text: str = ""
    absolute_text: str = \"\""""
assert old3 in text, "field anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("view_state exposes gauge and absolute text")
