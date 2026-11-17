
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        alert_lines = list(state.alarms)
        if state.warning_text and state.warning_text not in alert_lines:
            alert_lines.insert(0, state.warning_text)
        has_alert = bool(alert_lines)"""
new = """        alert_lines = list(state.alarms)
        if state.warning_text and state.warning_text not in alert_lines:
            alert_lines.insert(0, state.warning_text)
        has_alert = bool(alert_lines)
        # The list card reserves a strip for alerts.  When there is no alarm it
        # is not left empty: the derived physics of the running point (velocity,
        # Reynolds, actual/standard ratio) goes there.  An alarm always wins.
        hint_text = (""
                     if has_alert or self.is_grid
                     else getattr(state, "physics_hint", ""))"""
assert old in text, "alert anchor"
text = text.replace(old, new, 1)

old2 = """        self.alert.setText(" · ".join(alert_lines))
        self.alert.setToolTip(
            grid_tooltip if self.is_grid else "\\n".join(alert_lines))
        if has_alert:
            self.alert.setVisible(True)
            self._animate_alert(True)"""
new2 = """        self.alert.setText(hint_text or " · ".join(alert_lines))
        self.alert.setToolTip(
            grid_tooltip if self.is_grid else "\\n".join(alert_lines))
        if has_alert or hint_text:
            self.alert.setVisible(True)
            self._animate_alert(True)"""
assert old2 in text, "setText anchor"
text = text.replace(old2, new2, 1)

old3 = """        severe = state.status_tone == "error"
        self.alert.setStyleSheet(
            ("background:#FEECEC; color:#C0322F;" if severe
             else "background:#FEF3E2; color:#B54708;")
            + " border-radius:6px; padding:0px 7px; font-size:9.5px;"
        )"""
new3 = """        severe = state.status_tone == "error"
        if hint_text and not has_alert:
            # Neutral: this is information about the running point, not a fault.
            self.alert.setStyleSheet(
                "background:#EEF4FF; color:#316CF4;"
                " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )
        else:
            self.alert.setStyleSheet(
                ("background:#FEECEC; color:#C0322F;" if severe
                 else "background:#FEF3E2; color:#B54708;")
                + " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )"""
assert old3 in text, "style anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("list card shows the physics hint in the reserved strip")
