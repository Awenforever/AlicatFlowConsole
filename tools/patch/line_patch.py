
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
lines = p.read_text(encoding="utf-8").splitlines()

fixes = {
    2492: ("self.mapping.associated", "bool(self.mapping.column)"),
    3029: ("mapping.associated,", "bool(mapping.column),"),
    4567: ("not mapping.associated", "not mapping.column"),
    4705: ("mapping.associated", "mapping.column"),
    5548: ("m.associated)", "bool(m.column))"),
    6045: ("m.associated", "m.column"),
    6890: ("mapping.associated = True", "pass  # the column is the binding"),
    6992: ("dialog.result_mapping.associated = bool(dialog.result_mapping.column)",
           "match = dialog.result_mapping"),
    6868: ("previous = (mapping.column, mapping.header, mapping.associated) if mapping else None",
           "previous = (mapping.column, mapping.header) if mapping else None"),
}
for number, (old, new) in fixes.items():
    idx = number - 1
    if old not in lines[idx]:
        print("SKIP", number, repr(lines[idx]))
        continue
    lines[idx] = lines[idx].replace(old, new)
p.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("done")
