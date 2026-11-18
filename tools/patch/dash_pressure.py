
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

old = """            self._fmt_reading(getattr(snap, "pressure", None), 2,
                              units.get("pressure", "PSIA"), require_unit=True),"""
new = """            format_pressure(getattr(snap, "pressure", None),
                            getattr(self.cfg, "ui_pressure_unit", "PSIA")),"""
assert old in text, "dash pressure anchor"
text = text.replace(old, new, 1)
text = text.replace(
    "from ..units import", "from ..units import format_pressure,", 1) if "from ..units import" in text else text
p.write_text(text, encoding="utf-8")
print("dashboard follows the pressure unit")
