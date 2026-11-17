def parse_data_table(rows: list[str] | str) -> dict[str, dict[str, str]]:
    """Read a ??D* capability table into {variable name: {unit, min, max}}.

    Two layouts are in the field:
      * new (10v23): "B D05 005 Mass Flow  s decimal  7/2 012 02 SCCM"
        -> index, name, type, width/decimals, two codes, unit
      * old (GP07):  "A D05  Mass  signed  +00.000 +02.000  SLPM"
        -> name, type, min, max, unit
    Both end with the unit token, which is what we actually need: it tells us
    a device's engineering unit even when it cannot answer LS.
    """
    if isinstance(rows, str):
        rows = [rows]
    keywords = {
        "s", "string", "char", "signed", "unsigned", "decimal", "float",
        "double", "int", "integer",
    }
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        text = (row or "").strip()
        if not text:
            continue
        parts = text.split(None, 2)
        if len(parts) < 3 or not parts[1].upper().startswith("D"):
            continue
        body = parts[2].strip()
        if not body:
            continue
        fields = body.split()
        # Skip a leading numeric index (new layout) before the name.
        start = 0
        while start < len(fields) and re.fullmatch(r"\d{2,3}", fields[start]):
            start += 1
        name_fields: list[str] = []
        for field in fields[start:]:
            low = field.lower()
            if (low in keywords
                    or re.fullmatch(r"[+-]?\d+(?:\.\d+)?(?:/\d+)?", field)
                    or re.fullmatch(r"\d+", field)):
                break
            name_fields.append(field)
        name = " ".join(name_fields).lstrip("*").strip()
        if not name or "___" in name:
            continue
        unit = fields[-1]
        numbers = [f for f in fields[-3:-1]
                   if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", f)]
        out[name.lower()] = {
            "name": name,
            "unit": unit,
            "min": numbers[0] if len(numbers) > 0 else "",
            "max": numbers[1] if len(numbers) > 1 else "",
            "raw": text,
        }
    return out


def data_table_unit(rows: list[str] | str, variable: str = "mass") -> str:
    """Unit of one variable in a ??D* table ("mass" -> SCCM / SLPM / ...)."""
    table = parse_data_table(rows)
    key = variable.strip().lower()
    if key in table:
        return table[key].get("unit", "")
    for name, entry in table.items():
        if name.startswith(key):
            return entry.get("unit", "")
    return ""


