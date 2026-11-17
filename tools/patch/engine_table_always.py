
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "engine.py"
text = p.read_text(encoding="utf-8")

old = """        if not snap.unit_label:
            try:
                rows = self.bus.read_data_table(device)"""
new = """        # Read the capability table for every device, not only the ones that
        # cannot answer LS: it carries the engineering unit of each quantity,
        # which the settings dashboard shows and the documentation needs.
        if True:
            try:
                rows = self.bus.read_data_table(device)"""
assert old in text
text = text.replace(old, new, 1)

old2 = """                unit = (table.get("mass flow") or table.get("mass") or {}).get(
                    "unit", "")
                if unit and unit != "_":
                    snap.unit_label = unit"""
new2 = """                unit = (table.get("mass flow") or table.get("mass") or {}).get(
                    "unit", "")
                if unit and unit != "_" and not snap.unit_label:
                    snap.unit_label = unit"""
assert old2 in text
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("every device reads its capability table")
