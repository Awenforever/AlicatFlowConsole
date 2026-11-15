
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
t = root / "tests" / "test_core.py"
text = t.read_text(encoding="utf-8")
old = '''        cfg = default_config()
        for mapping in cfg.excel.mappings:
            mapping.associated = True
        data = load_workbook_data(cfg.excel, str(SOURCE), cfg.devices)'''
new = '''        cfg = default_config()
        # A fresh profile binds nothing; the test binds the columns the way an
        # operator would, by choosing a column per device.
        for mapping, column in zip(cfg.excel.mappings, ("H", "I", "J", "K")):
            mapping.column = column
        data = load_workbook_data(cfg.excel, str(SOURCE), cfg.devices)'''
if old not in text:
    raise SystemExit("not found")
t.write_text(text.replace(old, new), encoding="utf-8")
print("test rebound")
