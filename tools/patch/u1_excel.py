
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

e = ROOT / "alicat_console" / "excel_loader.py"
t = e.read_text(encoding="utf-8")
if "find_dwell_column" not in t:
    t = t.replace("from .models import (", "from .dwell import find_dwell_column, parse_dwell_seconds\nfrom .models import (", 1)
old = """    data.sheets = selected
    if not data.conditions:"""
new = """    data.sheets = selected
    _attach_dwell_columns(data)
    if not data.conditions:"""
assert old in t
t = t.replace(old, new, 1)

if "_attach_dwell_columns" not in t.split("def load_workbook_data")[0]:
    anchor = "def load_workbook_data("
    helper = '''def _attach_dwell_columns(data: WorkbookData) -> None:
    """Fill every condition's hold time from whatever column declares it.

    The hold column is optional: sheets without one keep the manual workflow.
    A condition whose cell is blank simply has no hold, which is different
    from a bad value and must not become an error.
    """
    for sheet, headers in (data.headers or {}).items():
        column = find_dwell_column(headers)
        if not column:
            continue
        if not data.dwell_column:
            data.dwell_column = column
        try:
            index = headers.index(column)
        except ValueError:
            continue
        letter = get_column_letter(index + 1)
        for condition in data.conditions:
            if condition.sheet != sheet:
                continue
            raw_value = (condition.source_values or {}).get(letter)
            seconds = parse_dwell_seconds(raw_value)
            if seconds is None:
                if raw_value not in (None, ""):
                    condition.warnings.append(
                        f"保温列 {column} 的值 {raw_value!r} 不是秒数，已忽略")
                continue
            condition.dwell_seconds = float(seconds)


'''
    t = t.replace(anchor, helper + anchor, 1)
e.write_text(t, encoding="utf-8")
print("excel dwell wired")
