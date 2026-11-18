
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = '''    if gas and label.lower().startswith(gas.lower()):
        rest = label[len(gas):].lstrip(" ·")
        rest = rest.lstrip("-–—: ").strip(" ·")
        if rest:
            return rest
    return ""'''
new = '''    if gas and label.lower().startswith(gas.lower()):
        rest = label[len(gas):].lstrip(" ·")
        rest = rest.lstrip("-–—: ").strip(" ·")
        if rest:
            return rest
    # A label that is the instrument's own nameplate ("<model> · S/N 565229")
    # has no gas prefix.  The serial is the part that identifies the unit, so
    # it goes in the header and the full model stays in the tooltip.
    marker = label.upper().find("S/N")
    if marker >= 0:
        return label[marker:].strip(" ·")
    return label'''
assert old in text, "nameplate anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("identity falls back to the nameplate, not the port id")
