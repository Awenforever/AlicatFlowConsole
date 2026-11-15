def _display_columns(headers_by_sheet: dict[str, list[str]]) -> list[tuple[str, str]]:
    """Columns the operator can bind, keyed by sheet when it matters.

    One sheet: plain letters ("H").  Several sheets: every sheet gets its own
    entry ("20kPa!H"), because the same letter can mean different things in
    different sheets and a device must be bindable to a specific one.
    """
    if len(headers_by_sheet) <= 1:
        headers = next(iter(headers_by_sheet.values()), [])
        return [
            (get_column_letter(idx + 1), label.strip())
            for idx, label in enumerate(headers)
            if label.strip()
        ]
    columns: list[tuple[str, str]] = []
    for sheet, headers in headers_by_sheet.items():
        for idx, label in enumerate(headers):
            if label.strip():
                columns.append((f"{sheet}!{get_column_letter(idx + 1)}",
                                label.strip()))
    return columns


def _split_column(key: str) -> tuple[str | None, str]:
    """Split "Sheet!H" into (sheet, letter); plain "H" has no sheet."""
    text = (key or "").strip()
    if not text:
        return None, ""
    if "!" in text:
        sheet, _, letter = text.rpartition("!")
        return sheet.strip(), letter.strip().upper()
    return None, text.upper()

