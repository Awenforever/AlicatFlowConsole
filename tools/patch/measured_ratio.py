
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "physics.py"
text = p.read_text(encoding="utf-8")

old = """def physics_hint(gas: str, mass_flow: float | None, volumetric: float | None,"""
new = '''def measured_ratio(volumetric: float | None,
                   mass_flow: float | None) -> float | None:
    """The meter's own volumetric-to-mass ratio, from two readings.

    This is the left-hand side of the comparison everyone wants to make: no
    assumption about ideal gas or reference temperature goes into it, only the
    two numbers the instrument reports in the same frame.  Both must be
    non-trivial, otherwise the division says nothing.
    """
    if volumetric is None or mass_flow is None:
        return None
    if abs(mass_flow) < 1e-9 or abs(volumetric) < 1e-9:
        return None
    return abs(volumetric) / abs(mass_flow)


def physics_hint(gas: str, mass_flow: float | None, volumetric: float | None,'''
assert old in text
text = text.replace(old, new, 1)

old2 = """    ratio = standard_ratio(pressure_psia, temperature_c)
    if ratio is not None:
        # Named after the two units it converts, so nobody has to remember what
        # "actual over standard" means: at 0.944, 500 SCCM is 472 CCM.
        label = unit_pair or "实际/标况"
        parts.append(f"{label} {ratio:.3f}")"""
new2 = """    derived = standard_ratio(pressure_psia, temperature_c)
    actual = measured_ratio(volumetric, mass_flow)
    label = unit_pair or "实际/标况"
    if actual is not None:
        # The device's own ratio needs no assumption at all, so it is what we
        # show; the ideal-gas number appears only when the two disagree, which
        # is exactly the case where the reference temperature matters.
        segment = f"{label} 实测 {actual:.3f}"
        if derived is not None and derived > 0:
            gap = abs(actual - derived) / derived
            if gap > 0.03:
                segment += f" · 推算 {derived:.3f}"
        parts.append(segment)
    elif derived is not None:
        # No usable flow, so nothing can be measured: say the number is derived.
        parts.append(f"{label} 推算 {derived:.3f}")"""
assert old2 in text
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("hint distinguishes measured from derived")
