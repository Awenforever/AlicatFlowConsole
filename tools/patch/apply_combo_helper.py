from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "theme.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "combo_popup_helper.py").read_text(encoding="utf-8")
anchor = "def install_popup_rounding(app) -> None:"
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("helper added")