
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
loader = root / "alicat_console" / "excel_loader.py"
text = loader.read_text(encoding="utf-8")

# 1. association == a chosen column
text = text.replace(
    "                if not mapping.enabled or not mapping.associated:",
    "                if not mapping.enabled or not mapping.column:")

# 2. header/data row defaults must not assume row 1/2
text = text.replace(
    "        header_row = max(1, int(cfg.header_row))\n"
    "        start_row = max(header_row + 1, int(cfg.data_start_row))",
    "        header_row = max(1, int(cfg.header_row or 1))\n"
    "        start_row = max(header_row + 1, int(cfg.data_start_row or 0))")

# 3. sequence/pressure/mixture only when the operator configured a column
old_block = (
    "            seq = _clean_text(_merged_value(ws, row, _column_index(cfg.sequence_column) or 1))\n"
    "            pressure = _parse_pressure(\n"
    "                _merged_value(ws, row, _column_index(cfg.pressure_column) or 2),\n"
    "                sheet_name,\n"
    "            )\n"
    "            mixture = _clean_text(\n"
    "                _merged_value(ws, row, _column_index(cfg.mixture_column) or 3)\n"
    "            )"
)
new_block = (
    "            # No configured column means no value: never fall back to A/B/C,\n"
    "            # which would silently adopt one particular workbook layout.\n"
    "            seq = \"\"\n"
    "            seq_col = _column_index(cfg.sequence_column)\n"
    "            if seq_col is not None:\n"
    "                seq = _clean_text(_merged_value(ws, row, seq_col))\n"
    "            pressure = None\n"
    "            pressure_col = _column_index(cfg.pressure_column)\n"
    "            if pressure_col is not None:\n"
    "                pressure = _parse_pressure(\n"
    "                    _merged_value(ws, row, pressure_col), sheet_name)\n"
    "            mixture = \"\"\n"
    "            mixture_col = _column_index(cfg.mixture_column)\n"
    "            if mixture_col is not None:\n"
    "                mixture = _clean_text(_merged_value(ws, row, mixture_col))"
)
if old_block not in text:
    raise SystemExit("sequence block not found")
text = text.replace(old_block, new_block)

# 4. no pressure from the sheet name (that was sample-specific)
old_parse = (
    "def _parse_pressure(value: Any, sheet_name: str) -> float | None:\n"
    "    num = _as_float(value)\n"
    "    if num is not None:\n"
    "        return num\n"
    "    match = _PRESSURE_RE.search(sheet_name)\n"
    "    return float(match.group(1)) if match else None"
)
new_parse = (
    "def _parse_pressure(value: Any, sheet_name: str = \"\") -> float | None:\n"
    "    \"\"\"Pressure is whatever the configured column holds — no sheet-name magic.\"\"\"\n"
    "    return _as_float(value)"
)
if old_parse not in text:
    raise SystemExit("parse_pressure block not found")
text = text.replace(old_parse, new_parse)
loader.write_text(text, encoding="utf-8")

models = root / "alicat_console" / "models.py"
mtext = models.read_text(encoding="utf-8")
for old, new in (
    ('    layout: str = "blocked"', '    layout: str = "auto"'),
    ('    header_token: str = "序号"', '    header_token: str = ""'),
    ('    header_row: int = 1', '    header_row: int = 0'),
    ('    data_start_row: int = 2', '    data_start_row: int = 0'),
    ('    pressure_column: str = "B"', '    pressure_column: str = ""'),
    ('    mixture_column: str = "C"', '    mixture_column: str = ""'),
    ('    sequence_column: str = "A"', '    sequence_column: str = ""'),
):
    if old in mtext:
        mtext = mtext.replace(old, new)
models.write_text(mtext, encoding="utf-8")
print("loader + models patched")
