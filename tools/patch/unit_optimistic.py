
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")
        if readback:
            return readback.lower()
        return normalize_unit(self.device.unit or "").lower()"""
new = """        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")
        requested = getattr(self, "_requested_unit", "")
        if requested:
            # The operator just changed the unit.  Until the device confirms
            # it, the whole card speaks the new unit, so the reading, the
            # setpoint and the full-scale caption cannot disagree.
            if readback and readback.lower() == requested.lower():
                self._requested_unit = ""
            else:
                return requested.lower()
        if readback:
            return readback.lower()
        return normalize_unit(self.device.unit or "").lower()"""
assert old in text, "display_unit anchor"
text = text.replace(old, new, 1)

old2 = """    def set_unit(self, unit: str) -> None:
        \"\"\"Re-label every readout after a unit change.\"\"\"
        self.device.unit = unit"""
new2 = """    def set_unit(self, unit: str) -> None:
        \"\"\"Re-label every readout after a unit change.\"\"\"
        self.device.unit = unit
        # Optimistic until the readback agrees; see display_unit().
        self._requested_unit = normalize_unit(unit or "")"""
assert old2 in text, "set_unit anchor"
text = text.replace(old2, new2, 1)

old3 = """        self._drag_active = False"""
if old3 in text:
    text = text.replace(old3, "        self._drag_active = False\n        self._requested_unit = \"\"", 1)
p.write_text(text, encoding="utf-8")
print("optimistic unit switch wired")
