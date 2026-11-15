
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "diagnostics.py"
text = p.read_text(encoding="utf-8")

old_hex = '''def _same_hex(left, right) -> bool:
    def norm(value) -> str:
        text = str(value or "").strip().upper()
        if not text:
            return ""
        return text[-4:].rjust(4, "0") if not text.startswith("0X") else text[2:]
    return bool(norm(left)) and norm(left) == norm(right)
'''
new_hex = '''def _same_hex(left, right) -> bool:
    """Compare a configured "0403" with the 0x403 an enumerate call returns."""
    def norm(value) -> str:
        if value is None or value == "":
            return ""
        if isinstance(value, int):
            return f"{value:04X}"
        text = str(value).strip().upper()
        if text.startswith("0X"):
            text = text[2:]
        return text[-4:].rjust(4, "0") if text.isdigit() or text.isalpha() else ""
    return bool(norm(left)) and norm(left) == norm(right)
'''
assert old_hex in text
text = text.replace(old_hex, new_hex, 1)

old_used = '''        if system_ports:
            fix = propose_port_fix(port, system_ports, used_ports - {port_id})'''
new_used = '''        if system_ports:
            # COM names already claimed by the other port groups must not be
            # proposed again: the operator configured them on purpose.
            claimed = {p.port.strip().upper() for p in cfg.ports
                       if p.port.strip() and p.id != port_id}
            fix = propose_port_fix(port, system_ports, claimed)'''
assert old_used in text
text = text.replace(old_used, new_used, 1)
p.write_text(text, encoding="utf-8")
print("diagnostics fixed")
