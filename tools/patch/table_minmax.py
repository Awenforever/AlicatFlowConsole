
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "protocol.py"
text = p.read_text(encoding="utf-8")
old = """        unit = fields[-1]
        numbers = [f for f in fields[-3:-1]
                   if re.fullmatch(r"[+-]?\\d+(?:\\.\\d+)?", f)]"""
new = """        unit = fields[-1]
        # New firmware prints a WIDTH column ("7/2") followed by two codes;
        # those are not a range, so only the old layout has min/max.
        has_width_column = any(re.fullmatch(r"\\d+/\\d+", f) for f in fields)
        numbers = [] if has_width_column else [
            f for f in fields[-3:-1]
            if re.fullmatch(r"[+-]?\\d+(?:\\.\\d+)?", f)]"""
assert old in text, "numbers anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("min/max only for the old layout")
