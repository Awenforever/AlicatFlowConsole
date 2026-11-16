
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# --- adaptive flow formatting -----------------------------------------
old = """def _fmt(value: float | None, digits: int = 3) -> str:
    return "—" if value is None else f"{value:.{digits}f}\""""
new = """def _fmt(value: float | None, digits: int = 3) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def _fmt_flow(value: float | None, unit: str = "") -> str:
    \"\"\"Format a reading with as much precision as it actually has.

    One decimal was fine for 250 sccm but turned every sub-0.1 reading into
    "0.0"; the dial now shows three decimals when the number is small, two in
    the units range and one once it is tens or more.
    \"\"\"
    if value is None:
        return "—"
    size = abs(value)
    digits = 3 if size < 1 else (2 if size < 10 else 1)
    return f"{value:.{digits}f}\""""
assert old in text, "fmt anchor"
text = text.replace(old, new, 1)

old2 = """        actual_text = "—" if self.actual is None else _fmt(self.actual, 1)"""
new2 = """        actual_text = _fmt_flow(self.actual)"""
assert old2 in text, "gauge reading anchor"
text = text.replace(old2, new2, 1)

# --- grid alert: the deviation line only -------------------------------
old3 = """        if self.is_grid:
            # A tile holds one alarm, not two.  Show the first one in full —
            # its number and tolerance are the part the operator acts on —
            # but never stack the deviation and the supply warning together.
            alert_lines = alert_lines[:1]
            has_alert = bool(alert_lines)"""
new3 = """        if self.is_grid:
            # A tile has room for one short line: the deviation with its
            # tolerance.  The supply hint is a sentence and never fits, so it
            # stays in the tooltip and the log.
            deviation = [t for t in alert_lines if t.startswith("流量偏差")]
            others = [t for t in alert_lines if not t.startswith("流量偏差")
                      and not t.startswith("疑似供气异常")]
            supply = [t for t in alert_lines if t.startswith("疑似供气异常")]
            alert_lines = (deviation or others or supply)[:1]
            has_alert = bool(alert_lines)"""
assert old3 in text, "grid alert anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("grid alert + adaptive reading patched")
