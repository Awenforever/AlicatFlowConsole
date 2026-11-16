from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "theme.py"
text = p.read_text(encoding="utf-8")
start = text.index("    QLabel#statusText {")
end = text.index("    QLabel#statusModePill {")
block = (root / "tools" / "patch" / "status_fonts.py").read_text(encoding="utf-8")
text = text[:start] + block + text[end:]
p.write_text(text, encoding="utf-8")
print("status fonts unified")