from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "card_scale_block.py").read_text(encoding="utf-8")
anchor = "    def set_drag_active(self, active: bool) -> None:"
assert anchor in text
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("set_ui_scale inserted")