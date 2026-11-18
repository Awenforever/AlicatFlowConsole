
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "physics.py"
text = p.read_text(encoding="utf-8")

old = """def physics_hint(gas: str, mass_flow: float | None, volumetric: float | None,
                 pressure_psia: float | None, temperature_c: float | None,
                 pipe_diameter_mm: float, full_scale: float,
                 velocity: float | None, unit_pair: str = "") -> str:"""
new = '''def standard_gap(measured: float | None,
                 derived: float | None) -> float | None:
    """Relative gap between the meter's ratio and the ideal-gas one."""
    if measured is None or derived is None or derived <= 0:
        return None
    return abs(measured - derived) / derived


STND_CONSISTENT = "一致"
STND_MISMATCH = "不一致"


def standard_verdict(measured: float | None,
                     derived: float | None,
                     tolerance: float = 0.03) -> str:
    """One word the operator can act on: 一致 / 不一致."""
    gap = standard_gap(measured, derived)
    if gap is None:
        return ""
    return STND_CONSISTENT if gap <= tolerance else STND_MISMATCH


def physics_hint(gas: str, mass_flow: float | None, volumetric: float | None,
                 pressure_psia: float | None, temperature_c: float | None,
                 pipe_diameter_mm: float, full_scale: float,
                 velocity: float | None, unit_pair: str = "") -> tuple[str, bool]:'''
assert old in text
text = text.replace(old, new, 1)

old2 = """    if not flowing:
        return \"\"
"""
new2 = """    if not flowing:
        return "", False
"""
assert old2 in text
text = text.replace(old2, new2, 1)

old3 = """    derived = standard_ratio(pressure_psia, temperature_c)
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
new3 = """    derived = standard_ratio(pressure_psia, temperature_c)
    actual = measured_ratio(volumetric, mass_flow)
    label = unit_pair or "实际/标况"
    gap = standard_gap(actual, derived)
    mismatch = gap is not None and gap > 0.03
    if gap is not None:
        # A bare number on either side is unreadable.  What the operator needs
        # is the comparison and its verdict; the two figures follow only when
        # they disagree, because that is when the detail helps.
        head = f"标况{STND_MISMATCH if mismatch else STND_CONSISTENT} 偏差 {gap * 100:.1f}%"
        if mismatch:
            head += f" · {label} 实测 {actual:.3f} ≠ 推算 {derived:.3f}"
        parts.append(head)
    elif derived is not None:
        # Flowing, but one of the two readings is unusable: say so instead of
        # presenting half an equation.
        parts.append(f"{label} 推算 {derived:.3f}（缺体积流量，无法对比）")"""
assert old3 in text
text = text.replace(old3, new3, 1)

old4 = """    if not parts:
        # Nothing measurable: an empty strip beats "管径未配置" on its own.
        return ""
    if pipe_diameter_mm <= 0:
        parts.append("管径未配置")
    return " · ".join(parts)"""
new4 = """    if not parts:
        # Nothing measurable: an empty strip beats "管径未配置" on its own.
        return "", False
    if not mismatch and re_number is not None:
        # Only when the strip has room: an inconsistency is the headline.
        parts.append(f"Re {re_number:.3g} {flow_regime(re_number)}")
    if pipe_diameter_mm <= 0:
        parts.append("管径未配置")
    return " · ".join(parts), mismatch"""
assert old4 in text
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")
print("hint now returns a verdict")
