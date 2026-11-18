def parse_manufacturer(rows: list[str] | str) -> dict[str, str]:
    """Pull model and serial out of a ??M* dump or a ??D* table.

    The two firmware generations place the block differently:
      * 10v23 answers ??M* with M00-M09 ("M04 Model Number ...",
        "M05 Serial Number ...")
      * GP07 only answers ??D*, and the same lines appear as data rows
        ("A M4 Mdl MC-2SLPM-D", "A M5 Serial No.  66740")
    Both are scanned here, so one parser covers either source.
    """
    if isinstance(rows, str):
        rows = [rows]
    out: dict[str, str] = {}
    for row in rows:
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", row or "")
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        match = re.match(r"^(\S+)\s+M0?(\d)\s+(.*)$", text)
        if not match:
            continue
        body = match.group(3).strip()
        low = body.lower()
        if "model" in low or low.startswith("mdl"):
            value = re.sub(r"^(model number|model no\.?|model|mdl)\s*[:：]?\s*",
                           "", body, flags=re.IGNORECASE)
            if value:
                out["model"] = value.strip()
        elif "serial" in low:
            value = re.sub(r"^(serial number|serial no\.?|serial|s/n)\s*[:：]?\s*",
                           "", body, flags=re.IGNORECASE)
            if value:
                out["serial"] = value.strip()
        elif "software" in low or "firmware" in low:
            value = re.sub(r"^(software revision|software|firmware)\s*[:：]?\s*",
                           "", body, flags=re.IGNORECASE)
            if value:
                out["firmware"] = value.strip()
    return out


