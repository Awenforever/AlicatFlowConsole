from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")

p = root / "alicat_console" / "units.py"
t = p.read_text(encoding="utf-8")
addition = '''

def split_gauge(value_psia: float | None,
                zero_psia: float | None) -> tuple[str, str]:
    """Return (sign, "123.4 kPa") so the sign can hold its own column.

    A gauge reading crosses zero often - vented, pressurised, pumped down -
    and a sign that appears and disappears shifts every digit after it.  The
    caller renders the sign in a fixed-width slot instead.
    """
    if value_psia is None or zero_psia is None:
        return "", "—"
    delta_kpa = (value_psia - zero_psia) * PSI_TO_KPA
    if abs(delta_kpa) < 0.05:
        return "", "0.0 kPa"
    sign = "+" if delta_kpa > 0 else "-"
    return sign, f"{abs(delta_kpa):.1f} kPa"
'''.lstrip('\n')
if "def split_gauge" not in t:
    t = t.rstrip("\n") + "\n\n" + addition
p.write_text(t, encoding="utf-8")

p2 = root / "alicat_console" / "ui" / "view_state.py"
t2 = p2.read_text(encoding="utf-8")
t2 = t2.replace("from ..units import format_gauge, format_pressure",
                "from ..units import format_gauge, format_pressure, split_gauge", 1)
old = """    gauge_text = format_gauge(snap.pressure, snap.gauge_zero)"""
new = """    gauge_sign, gauge_value = split_gauge(snap.pressure, snap.gauge_zero)
    gauge_text = format_gauge(snap.pressure, snap.gauge_zero)"""
assert old in t2
t2 = t2.replace(old, new, 1)
old2 = """        gauge_text=gauge_text,"""
new2 = """        gauge_text=gauge_value,
        gauge_sign=gauge_sign,"""
assert old2 in t2
t2 = t2.replace(old2, new2, 1)
old3 = """    gauge_text: str = """""
new3 = """    gauge_text: str = ""
    gauge_sign: str = """""
assert old3 in t2
t2 = t2.replace(old3, new3, 1)
p2.write_text(t2, encoding="utf-8")
print("split_gauge added")