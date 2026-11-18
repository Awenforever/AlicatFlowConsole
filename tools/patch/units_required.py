
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

old = """    @staticmethod
    def _fmt_reading(value, places, unit: str) -> str:
        \"\"\"One dashboard cell; a device that cannot report it shows an em dash.\"\"\"
        if value is None:
            return "—"
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "—"
        if places is None:
            magnitude = abs(number)
            places = 3 if magnitude < 1 else (2 if magnitude < 10 else 1)
        text = f"{number:.{places}f}"
        return f"{text} {unit}".strip() if unit else text"""
new = """    @staticmethod
    def _fmt_reading(value, places, unit: str,
                     require_unit: bool = False) -> str:
        \"\"\"One dashboard cell; a device that cannot report it shows an em dash.

        require_unit is for the physical quantities: a bare "0.0" in the 累计
        column says nothing, so an unknown unit is shown as an em dash instead
        of a number the reader has to guess at.
        \"\"\"
        if value is None:
            return "—"
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "—"
        if require_unit and not unit:
            return "—"
        if places is None:
            magnitude = abs(number)
            places = 3 if magnitude < 1 else (2 if magnitude < 10 else 1)
        text = f"{number:.{places}f}"
        return f"{text} {unit}".strip() if unit else text"""
assert old in text, "fmt anchor"
text = text.replace(old, new, 1)

old2 = """            self._fmt_reading(getattr(snap, "pressure", None), 2,
                              units.get("pressure", "PSIA")),
            self._fmt_reading(getattr(snap, "temperature", None), 1, "°C"),
            self._fmt_reading(getattr(snap, "volumetric_flow", None), None,
                              units.get("volumetric", "")),
            self._fmt_reading(getattr(snap, "mass_flow", None), None,
                              units.get("mass", "")),
            self._fmt_reading(getattr(snap, "setpoint", None), None,
                              units.get("setpoint", "")),
            self._fmt_reading(getattr(snap, "total", None), 1,
                              units.get("total", "")),"""
new2 = """            self._fmt_reading(getattr(snap, "pressure", None), 2,
                              units.get("pressure", "PSIA"), require_unit=True),
            self._fmt_reading(getattr(snap, "temperature", None), 1, "°C"),
            self._fmt_reading(getattr(snap, "volumetric_flow", None), None,
                              units.get("volumetric", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "mass_flow", None), None,
                              units.get("mass", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "setpoint", None), None,
                              units.get("setpoint", ""), require_unit=True),
            self._fmt_reading(getattr(snap, "total", None), 1,
                              units.get("total", ""), require_unit=True),"""
assert old2 in text, "cells anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("dashboard shows an em dash when the unit is unknown")
