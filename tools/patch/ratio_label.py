
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "physics.py"
text = p.read_text(encoding="utf-8")

old = """def physics_hint(gas: str, mass_flow: float | None, volumetric: float | None,
                 pressure_psia: float | None, temperature_c: float | None,
                 pipe_diameter_mm: float, full_scale: float,
                 velocity: float | None) -> str:"""
new = """def flow_unit_pair(mass_unit: str, volumetric_unit: str) -> str:
    \"\"\"Return "CCM/SCCM" (or LPM/SLPM) for the actual-over-standard ratio.\"\"\"
    actual = (volumetric_unit or "").strip().upper()
    standard = (mass_unit or "").strip().upper()
    if actual and standard and actual != standard:
        return f"{actual}/{standard}"
    if actual:
        return actual
    return ""


def physics_hint(gas: str, mass_flow: float | None, volumetric: float | None,
                 pressure_psia: float | None, temperature_c: float | None,
                 pipe_diameter_mm: float, full_scale: float,
                 velocity: float | None, unit_pair: str = "") -> str:"""
assert old in text
text = text.replace(old, new, 1)

old2 = """    ratio = standard_ratio(pressure_psia, temperature_c)
    if ratio is not None:
        parts.append(f"实际/标况 {ratio:.3f}")"""
new2 = """    ratio = standard_ratio(pressure_psia, temperature_c)
    if ratio is not None:
        # Named after the two units it converts, so nobody has to remember what
        # "actual over standard" means: at 0.944, 500 SCCM is 472 CCM.
        label = unit_pair or "实际/标况"
        parts.append(f"{label} {ratio:.3f}")"""
assert old2 in text
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("ratio label named after its units")
