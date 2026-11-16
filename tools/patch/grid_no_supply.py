
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """            deviation = [t for t in alert_lines if t.startswith("流量偏差")]
            others = [t for t in alert_lines if not t.startswith("流量偏差")
                      and not t.startswith("疑似供气异常")]
            supply = [t for t in alert_lines if t.startswith("疑似供气异常")]
            alert_lines = (deviation or others or supply)[:1]
            has_alert = bool(alert_lines)"""
new = """            deviation = [t for t in alert_lines if t.startswith("流量偏差")]
            others = [t for t in alert_lines if not t.startswith("流量偏差")
                      and not t.startswith("疑似供气异常")]
            # No supply fallback: that sentence is a paragraph and a tile can
            # never hold it.  With nothing short to say the tile stays quiet;
            # the full text is still in the tooltip.
            alert_lines = (deviation or others)[:1]
            has_alert = bool(alert_lines)
            grid_tooltip = "\\n".join(original_alert_lines)"""
assert old in text, "grid alert anchor"
text = text.replace(old, new, 1)

old2 = """        alert_lines = list(state.alarms)
        if state.warning_text and state.warning_text not in alert_lines:
            alert_lines.insert(0, state.warning_text)
        has_alert = bool(alert_lines)"""
new2 = """        alert_lines = list(state.alarms)
        if state.warning_text and state.warning_text not in alert_lines:
            alert_lines.insert(0, state.warning_text)
        has_alert = bool(alert_lines)
        original_alert_lines = list(alert_lines)"""
assert old2 in text, "alert list anchor"
text = text.replace(old2, new2, 1)

old3 = """        self.alert.setText(" · ".join(alert_lines))
        self.alert.setToolTip("\\n".join(alert_lines))"""
new3 = """        self.alert.setText(" · ".join(alert_lines))
        self.alert.setToolTip(
            grid_tooltip if self.is_grid else "\\n".join(alert_lines))"""
assert old3 in text, "tooltip anchor"
text = text.replace(old3, new3, 1)

# grid_tooltip needs a default for the list branch
old4 = """        original_alert_lines = list(alert_lines)"""
new4 = """        original_alert_lines = list(alert_lines)
        grid_tooltip = "\\n".join(original_alert_lines)"""
assert old4 in text
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")
print("grid keeps the deviation only")
