
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# card always renders kPa now
old = """        self.pressure_label.setText(
            format_pressure(state.pressure, self.pressure_unit))"""
new = """        # Absolute pressure is read in PSIA and shown in kPa; the conversion
        # lives here, the instrument is never reconfigured.
        self.pressure_label.setText(format_pressure(state.pressure, "kPa"))"""
assert text.count(old) == 2, text.count(old)
text = text.replace(old, new)

old2 = """    ALERT_RESERVE = 18
    # Display-only pressure unit; the instrument always reports PSIA.
    pressure_unit = "PSIA\""""
new2 = """    ALERT_RESERVE = 18"""
assert old2 in text, "attribute anchor"
text = text.replace(old2, new2, 1)

old3 = """    def set_pressure_unit(self, unit: str) -> None:
        # Display-only: the device always reports PSIA.
        self.pressure_unit = normalize_pressure_unit(unit)

"""
assert old3 in text, "setter anchor"
text = text.replace(old3, "", 1)

old4 = """    def apply_pressure_unit(self, unit: str) -> None:
        \"\"\"Re-render every card after the display unit changed.\"\"\"
        unit = normalize_pressure_unit(unit)
        for card in self.cards.values():
            card.set_pressure_unit(unit)
        self._update_cards()

"""
assert old4 in text, "apply anchor"
text = text.replace(old4, "", 1)

old5 = """        card.set_pressure_unit(getattr(self.cfg, "ui_pressure_unit", "PSIA"))
"""
assert old5 in text, "creation anchor"
text = text.replace(old5, "", 1)

old6 = """        self.cfg = dialog.cfg
        self.apply_pressure_unit(getattr(self.cfg, "ui_pressure_unit", "PSIA"))"""
new6 = """        self.cfg = dialog.cfg"""
assert old6 in text, "settings anchor"
text = text.replace(old6, new6, 1)
p.write_text(text, encoding="utf-8")
print("cards always show kPa")
