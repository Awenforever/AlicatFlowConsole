
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """            self.cfg.ui_gauge_tolerance_pct,
            self.cfg.ui_trend_window_s,
        )
        card.set_mapping(self._mappings.get(device_id))"""
new = """            self.cfg.ui_gauge_tolerance_pct,
            self.cfg.ui_trend_window_s,
        )
        card.set_pressure_unit(getattr(self.cfg, "ui_pressure_unit", "PSIA"))
        card.set_mapping(self._mappings.get(device_id))"""
assert old in text, "ctor anchor"
text = text.replace(old, new, 1)

# refresh every card when the preference changes
old2 = """    def set_pressure_unit(self, unit: str) -> None:"""
new2 = """    def apply_pressure_unit(self, unit: str) -> None:
        unit = normalize_pressure_unit(unit)
        for card in self.cards.values():
            card.set_pressure_unit(unit)
        self._update_cards()

    def set_pressure_unit(self, unit: str) -> None:"""
assert old2 in text
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("cards follow the configured pressure unit")
