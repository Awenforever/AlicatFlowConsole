
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        self.alert.setText(hint_text or " · ".join(alert_lines))
        self.alert.setToolTip(
            grid_tooltip if self.is_grid else "\\n".join(alert_lines))"""
new = """        self.alert.setText(hint_text or " · ".join(alert_lines))
        if hint_text and not has_alert:
            # Say where the number comes from: it is arithmetic on the pressure
            # and temperature, not something the meter reports, and the
            # reference temperature behind SCCM is still unconfirmed here.
            self.alert.setToolTip(
                hint_text + "\\n\\n"
                "由绝压与温度按理想气体推算（参考状态 0 °C、1 atm），"
                "不是设备直接测量的量。\\n"
                "若该表以 25 °C 为标况，同一工况下该比值约为 1.031 而非 0.945。\\n"
                "通气后可用设备自身 CCM 与 SCCM 之比核对。"
            )
        else:
            self.alert.setToolTip(
                grid_tooltip if self.is_grid else "\\n".join(alert_lines))"""
assert old in text, "tooltip anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("hint tooltip explains the derivation")
