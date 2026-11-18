
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

# give every card the configured pressure unit at creation and on change
old = """            card = DeviceCard(device, index, view_mode=self.view_mode)"""
if old not in text:
    # find the real construction line
    import re
    m = re.search(r"\n(\s+)card = DeviceCard\([^\n]+\)\n", text)
    assert m, "DeviceCard construction not found"
    old = m.group(0)
new = old.rstrip("\n") + "\n" + old[:len(old) - len(old.lstrip("\n"))] + \
    old.split("card = ")[0].lstrip("\n") + \
    "card.set_pressure_unit(getattr(self.cfg, 'ui_pressure_unit', 'PSIA'))\n"
print(repr(old))
print("---")
print(repr(new))
