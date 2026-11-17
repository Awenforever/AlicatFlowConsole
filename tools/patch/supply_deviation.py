
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "view_state.py"
text = p.read_text(encoding="utf-8")

old = """    # Every non-ok tone needs a line of text behind it: the badge alone used
    # to say "告警" with nothing in the card or the log saying why.
    if dev is not None and dev > tolerance_pct and not settling:
        alarms.append(f"流量偏差 {dev:.1f}%（超出 ±{tolerance_pct:g}%）")
    if supply_warning is not None:
        alarms.append("疑似供气异常：" + supply_warning.text)"""
new = """    # One deviation statement, computed once: the grid tile shows this and
    # nothing else, and a supply alarm must never hide the number behind it.
    deviation_line = ""
    if dev is not None:
        if dev > tolerance_pct:
            deviation_line = f"流量偏差 {dev:.1f}%（超出 ±{tolerance_pct:g}%）"
        else:
            deviation_line = f"流量偏差 {dev:.1f}%（±{tolerance_pct:g}% 内）"
    # Every non-ok tone needs a line of text behind it: the badge alone used
    # to say "告警" with nothing in the card or the log saying why.
    if dev is not None and dev > tolerance_pct and not settling:
        alarms.append(deviation_line)
    if supply_warning is not None:
        alarms.append("疑似供气异常：" + supply_warning.text)
        # A supply fault is about the pressure behind the loop; the flow
        # deviation is still the number the operator acts on, so it rides
        # along even when the reading is still settling.
        if deviation_line and deviation_line not in alarms:
            alarms.append(deviation_line)"""
assert old in text, "alarms anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("deviation line always accompanies a supply warning")
