
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

bad = """    def apply_pressure_unit(self, unit: str) -> None:
        unit = normalize_pressure_unit(unit)
        for card in self.cards.values():
            card.set_pressure_unit(unit)
        self._update_cards()

"""
assert bad in text
text = text.replace(bad, "", 1)

anchor = """    def open_diagnostics(self) -> None:"""
assert anchor in text
good = """    def apply_pressure_unit(self, unit: str) -> None:
        \"\"\"Re-render every card after the display unit changed.\"\"\"
        unit = normalize_pressure_unit(unit)
        for card in self.cards.values():
            card.set_pressure_unit(unit)
        self._update_cards()

"""
text = text.replace(anchor, good + anchor, 1)
p.write_text(text, encoding="utf-8")
print("apply_pressure_unit moved to MainWindow")
