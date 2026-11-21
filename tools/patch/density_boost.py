
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\card_metrics.py')
t = p.read_text(encoding='utf-8')
old = '''    def scaled(self, s: float) -> "CardMetrics":
        s = max(0.85, min(2.6, float(s)))'''
assert old in t, 'scaled anchor'
new = '''    def scaled(self, s: float) -> "CardMetrics":
        s = max(0.85, min(2.6, float(s)))
        # Optical correction: linear scaling alone makes a big tile look thin.
        # Above ~1.5 the type, icons and strip bend upwards a little faster
        # than the box, which restores the density the 300 px design has.
        boost = 1.0 + 0.10 * max(0.0, s - 1.5)'''
t = t.replace(old, new, 1)
old2 = '''        scaled = replace(self, **ints, **floats)'''
assert old2 in t, 'replace anchor'
new2 = '''        scaled = replace(self, **ints, **floats)
        # apply the optical boost to the type-bearing tokens only
        for key in ("gas_font", "unit_font", "badge_font",
                    "setpoint_caption_font", "setpoint_font",
                    "grid_setpoint_font", "grid_range_font", "actual_font",
                    "unit_caption_font", "meta_font", "alert_font",
                    "telemetry_font", "sign_font"):
            setattr(scaled, key, getattr(scaled, key) * boost)
        for key in ("action_btn", "action_icon", "role_mark_w",
                    "role_mark_h", "badge_height"):
            setattr(scaled, key, max(1, int(round(getattr(scaled, key) * boost))))'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')

p2 = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t2 = p2.read_text(encoding='utf-8')
old3 = '''        stroke = int(round((9 if w < 250 else 10) * self.scale))'''
assert old3 in t2, 'stroke anchor'
new3 = '''        # A large dial needs a heavier band or it reads as a hairline.
        stroke_boost = 1.0 + 0.18 * max(0.0, self.scale - 1.5)
        stroke = int(round((9 if w < 250 else 10) * self.scale * stroke_boost))'''
t2 = t2.replace(old3, new3, 1)
p2.write_text(t2, encoding='utf-8')
print('optical density boost added')
