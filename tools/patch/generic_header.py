
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "excel_loader.py"
text = p.read_text(encoding="utf-8")

old_detect = text[text.index("def _detect_header_row(ws: Any) -> int:"):text.index("def _find_header_rows(")]
new_detect = '''def _detect_header_row(ws: Any) -> tuple[int, int]:
    """Find (header_row, first_data_row) without assuming any layout.

    A header row is the row just above the first row that carries a number.
    If the very first row already has numbers the sheet has no header and the
    data starts there.  Scanning stops at the first numeric row, so a notes
    row further down can never steal the header (it has no data above it).
    """
    limit = min(ws.max_row, 400)
    max_col = max(1, ws.max_column)
    first_numeric = 0
    for row in range(1, limit + 1):
        for col in range(1, max_col + 1):
            value = ws.cell(row, col).value
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                first_numeric = row
                break
        if first_numeric:
            break
    if not first_numeric:
        return 1, 1
    header_row = first_numeric
    for row in range(first_numeric - 1, 0, -1):
        values = [_clean_text(ws.cell(row, c).value) for c in range(1, max_col + 1)]
        labels = [v for v in values if v]
        has_number = any(_as_float(v) is not None for v in labels)
        if len(labels) >= 2 and not has_number:
            header_row = row
            break
    return header_row, max(header_row + 1, first_numeric)


def _row_has_number(ws: Any, row: int, max_col: int) -> bool:
    for col in range(1, max_col + 1):
        value = ws.cell(row, col).value
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        if isinstance(value, str) and _as_float(value) is not None:
            return True
    return False


'''
text = text.replace(old_detect, new_detect)

old_auto = '''        header_row = _detect_header_row(ws)
        if not header_row:
            errors.append(f"工作表 {sheet_name} 无法识别表头行。")
            continue
        sub = copy.deepcopy(cfg)
        sub.layout = "flat"
        sub.sheets = [sheet_name]
        sub.header_row = header_row
        sub.data_start_row = header_row + 1
        sub.data_end_row = None'''
new_auto = '''        header_row, data_first = _detect_header_row(ws)
        sub = copy.deepcopy(cfg)
        sub.layout = "flat"
        sub.sheets = [sheet_name]
        sub.header_row = header_row
        sub.data_start_row = data_first
        sub.data_end_row = None'''
if old_auto not in text:
    raise SystemExit("auto block not found")
text = text.replace(old_auto, new_auto)

# row existence: any numeric cell, not only bound columns
old_row = "            if not row_has_data:\n                continue"
new_row = ("            if not row_has_data and not _row_has_number(\n"
           "                    ws, row, ws.max_column):\n                continue")
if old_row not in text:
    raise SystemExit("row rule not found")
text = text.replace(old_row, new_row)
p.write_text(text, encoding="utf-8")
print("loader patched")
