
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "excel_loader.py"
text = p.read_text(encoding="utf-8")
start = text.index("def _display_columns(")
end = text.index("def _detect_header_row(")
block = (root / "tools" / "patch" / "sheet_columns.py").read_text(encoding="utf-8")
text = text[:start] + block + text[end:]

# mapping application honours the sheet part
text = text.replace(
    """            for mapping in cfg.mappings:
                if not mapping.enabled or not mapping.column:
                    continue
                col = _column_index(mapping.column)""",
    """            for mapping in cfg.mappings:
                if not mapping.enabled or not mapping.column:
                    continue
                bound_sheet, letter = _split_column(mapping.column)
                if bound_sheet and bound_sheet != sheet_name:
                    continue
                col = _column_index(letter)""")

# validation of the invalid letter must use the letter too
text = text.replace(
    '                    errors.append(f"映射列 {mapping.column!r} 无效。")',
    '                    errors.append(f"映射列 {mapping.column!r} 无效。")')

# blocked reader compatibility
text = text.replace(
    """                col = _column_index(mapping.column)
                if col is None:""",
    """                _bound_sheet, _letter = _split_column(mapping.column)
                if _bound_sheet and _bound_sheet != sheet_name:
                    continue
                col = _column_index(_letter)
                if col is None:""")
p.write_text(text, encoding="utf-8")
print("sheet-qualified columns wired")
