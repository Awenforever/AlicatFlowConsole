from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = """    if abs(setpoint) < 1e-12:
        error_pct = abs(actual) / full_scale * 100.0
    else:
        error_pct = abs(actual - setpoint) / abs(setpoint) * 100.0
    if actual > full_scale:
        return "#C0322F", af, sf, "超出满量程", False, True
    if error_pct <= tolerance_pct:
        return device_color_hex, af, sf, "完美", True, False
    if error_pct <= max(8.0, tolerance_pct * 2):
        return dim_color(device_color_hex), af, sf, "有偏差", False, False
    return "#C0322F", af, sf, "告警", False, True"""
new = """    # A percentage of the setpoint alone is meaningless at small flows: 2 % of
    # 0.05 slpm is 1 count, tighter than the sensor noise, so the card would
    # never read 完美.  The band is therefore the larger of the relative
    # tolerance and 0.5 % of full scale, which is the resolution the meter
    # actually offers.
    error = abs(actual - setpoint)
    band = max(abs(setpoint) * tolerance_pct / 100.0, full_scale * 0.005)
    wide = max(abs(setpoint) * max(8.0, tolerance_pct * 2) / 100.0,
               full_scale * 0.02)
    if actual > full_scale:
        return "#C0322F", af, sf, "超出满量程", False, True
    if error <= band:
        return device_color_hex, af, sf, "完美", True, False
    if error <= wide:
        return dim_color(device_color_hex), af, sf, "有偏差", False, False
    return "#C0322F", af, sf, "告警", False, True"""
assert old in t, "tolerance anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("T33 applied")