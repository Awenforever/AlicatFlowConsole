
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")
old = """                        "pressure": snap.pressure,
                        "temperature": snap.temperature,"""
new = """                        "pressure": snap.pressure,
                        "temperature": snap.temperature,
                        "total": snap.total,"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("probe reports totalizer")
