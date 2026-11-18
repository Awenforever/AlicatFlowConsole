
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
text = text.replace(
    "from ..units import (FLOW_UNITS, conversion_factor, format_pressure,\n"
    "                    normalize_pressure_unit, normalize_unit, same_unit)",
    "from ..units import (FLOW_UNITS, conversion_factor, format_pressure,\n"
    "                    normalize_unit, same_unit)", 1)
p.write_text(text, encoding="utf-8")
print("unused import dropped")
