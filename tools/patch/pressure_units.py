
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) units: pressure conversion
p = root / "alicat_console" / "units.py"
text = p.read_text(encoding="utf-8")
addition = '''

# --------------------------------------------------------------------------
# pressure
# --------------------------------------------------------------------------
# Display-only conversion.  The instrument always reports absolute pressure in
# PSIA and every internal rule (supply diagnosis, Re, density) works in PSIA,
# so this never changes what the device is set to.
PSI_TO_KPA = 6.894757293168361
PRESSURE_UNITS = ("PSIA", "kPa")


def normalize_pressure_unit(unit: str) -> str:
    raw = (unit or "").strip().upper().replace(" ", "")
    if raw in ("KPA", "KPAABS", "KPAA"):
        return "kPa"
    return "PSIA"


def convert_pressure(value_psia: float | None, unit: str) -> float | None:
    if value_psia is None:
        return None
    if normalize_pressure_unit(unit) == "kPa":
        return value_psia * PSI_TO_KPA
    return value_psia


def format_pressure(value_psia: float | None, unit: str = "PSIA") -> str:
    """Value plus unit, ready for a label; an em dash when there is none."""
    if value_psia is None:
        return "—"
    target = normalize_pressure_unit(unit)
    converted = convert_pressure(value_psia, target)
    places = 1 if target == "kPa" else 2
    return f"{converted:.{places}f} {target}"
'''
if "PSI_TO_KPA" not in text:
    text = text.rstrip("\n") + "\n" + addition
p.write_text(text, encoding="utf-8")

# 2) config field
p2 = root / "alicat_console" / "models.py"
t2 = p2.read_text(encoding="utf-8")
old = """    ui_gauge_tolerance_pct: float = 2.0"""
new = """    ui_gauge_tolerance_pct: float = 2.0
    # Absolute pressure is read in PSIA; the operator may prefer kPa on screen.
    ui_pressure_unit: str = "PSIA\""""
assert old in t2
t2 = t2.replace(old, new, 1)
p2.write_text(t2, encoding="utf-8")
print("pressure unit plumbing added")
