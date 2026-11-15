
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "excel_loader.py"
text = p.read_text(encoding="utf-8")

# headerless grids: first numeric row means there is no header row
old = '''    if not first_numeric:
        return 1, 1
    header_row = first_numeric
    for row in range(first_numeric - 1, 0, -1):'''
new = '''    if not first_numeric:
        return 1, 1
    if first_numeric == 1:
        return 0, 1
    header_row = first_numeric
    for row in range(first_numeric - 1, 0, -1):'''
if old not in text:
    raise SystemExit("detect tail not found")
text = text.replace(old, new)

# flat reader: row 0 means "no header; data starts at row 1"
old_flat = '''        header_row = max(1, int(cfg.header_row or 1))
        start_row = max(header_row + 1, int(cfg.data_start_row or 0))
        end_row = int(cfg.data_end_row) if cfg.data_end_row else ws.max_row
        headers_by_sheet[sheet_name] = [
            _header_value(ws, header_row, c)
            for c in range(1, ws.max_column + 1)
        ]'''
new_flat = '''        header_row = int(cfg.header_row or 0)
        start_row = max(header_row + 1, int(cfg.data_start_row or 0))
        end_row = int(cfg.data_end_row) if cfg.data_end_row else ws.max_row
        headers_by_sheet[sheet_name] = (
            [_header_value(ws, header_row, c) for c in range(1, ws.max_column + 1)]
            if header_row > 0 else [""] * ws.max_column
        )'''
if old_flat not in text:
    raise SystemExit("flat header block not found")
text = text.replace(old_flat, new_flat)
p.write_text(text, encoding="utf-8")
print("headerless supported")
