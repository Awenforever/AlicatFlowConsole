from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "theme.py"
text = p.read_text(encoding="utf-8")
start = text.index("def round_popup(widget) -> None:")
end = text.index("def install_popup_rounding(app) -> None:")
block = (root / "tools" / "patch" / "popup_mask.py").read_text(encoding="utf-8")
text = text[:start] + block + chr(10) + text[end:]
p.write_text(text, encoding="utf-8")
print("round_popup replaced")