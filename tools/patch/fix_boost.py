
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\card_metrics.py')
t = p.read_text(encoding='utf-8')
start = t.index('    def scaled(self, s: float) -> "CardMetrics":')
end = t.index('    @property\n    def scale(self) -> float:')
body = '''    TYPE_TOKENS = (
        "gas_font", "unit_font", "badge_font", "setpoint_caption_font",
        "setpoint_font", "grid_setpoint_font", "grid_range_font",
        "actual_font", "unit_caption_font", "meta_font", "alert_font",
        "telemetry_font", "sign_font",
    )
    WEIGHT_TOKENS = ("action_btn", "action_icon", "role_mark_w",
                     "role_mark_h", "badge_height")

    def scaled(self, s: float) -> "CardMetrics":
        s = max(0.85, min(2.6, float(s)))
        # Linear scaling alone makes a big tile look thin: above ~1.5 the type
        # and the small controls grow a little faster than the box, which
        # keeps the density of the 300 px design instead of fading out.
        boost = 1.0 + 0.10 * max(0.0, s - 1.5)
        ints: dict[str, int] = {}
        floats: dict[str, float] = {}
        for key, value in self.__dict__.items():
            if key == "design_width":
                continue
            factor = s * (boost if key in self.TYPE_TOKENS
                          or key in self.WEIGHT_TOKENS else 1.0)
            if isinstance(value, int):
                ints[key] = max(1, int(round(value * factor)))
            else:
                floats[key] = float(value) * factor
        return replace(self, **ints, **floats)

'''
t = t[:start] + body + t[end:]
p.write_text(t, encoding='utf-8')
print('scaled() rewritten without frozen mutation')
