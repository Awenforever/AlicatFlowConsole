
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "linkcheck.py"
text = p.read_text(encoding="utf-8")

old = '''def adapter_label(port_name: str) -> str:
    target = (port_name or "").strip().upper()
    for info in list_serial_port_info():
        if (info.device or "").strip().upper() == target:
            parts = [info.description or ""]
            ids = "/".join(part for part in (info.vid, info.pid) if part)
            if ids:
                parts.append(ids)
            if info.serial_number:
                parts.append(info.serial_number)
            return " · ".join(part for part in parts if part)
    return ""'''
new = '''def adapter_label(port_name: str) -> str:
    """Describe the adapter behind a COM name (driver name, VID/PID, serial)."""
    target = (port_name or "").strip().upper()
    for info in list_serial_port_info():
        if (str(info.get("device", ""))).strip().upper() != target:
            continue
        parts = [str(info.get("description") or "")]
        vid = info.get("vid")
        pid = info.get("pid")
        if vid is not None and pid is not None:
            parts.append(f"VID_{vid:04X}&PID_{pid:04X}")
        if info.get("serial_number"):
            parts.append(str(info["serial_number"]))
        return " · ".join(part for part in parts if part)
    return ""'''
assert old in text, "adapter anchor"
text = text.replace(old, new, 1)

text = text.replace("            name = resolve_port_name(cfg, allow_scan=True)",
                    "            name = resolve_port_name(cfg)", 1)
p.write_text(text, encoding="utf-8")
print("linkcheck aligned with transport helpers")
