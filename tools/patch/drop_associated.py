
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

def edit(path, pairs):
    p = root / path
    text = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f"NOT FOUND {path}: {old[:60]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print("ok", path)

# model: the flag is gone; the column is the binding
edit("alicat_console/models.py", [
    ("    associated: bool = False\n"
     "    # Set by demo mode, which binds every mapping so the simulator has targets.\n"
     "    # The dialogs show such a binding as \"演示自动\", never as an operator choice.\n"
     "    auto_associated: bool = False\n", ""),
])
edit("alicat_console/excel_loader.py", [
    ("            if not mapping.associated:\n                continue",
     "            if not mapping.column:\n                continue"),
    ("    active = [m for m in mappings if m.enabled and m.associated]",
     "    active = [m for m in mappings if m.enabled and m.column]"),
])
edit("alicat_console/ui/device_dialog.py", [
    ('        auto = bool(getattr(self.mapping, "auto_associated", False)) if mapped else False\n', ""),
    ('            if auto and associated and letter == current:\n                label += "（演示自动）"\n', ""),
    ("        mapping.associated = bool(column)\n", ""),
])
edit("alicat_console/ui/dialogs.py", [
    ("        new_mapping.associated = bool(new_mapping.column)\n", ""),
    ('                if getattr(m, "auto_associated", False) and letter == m.column:\n                    label += "（演示自动）"\n', ""),
    ("                associated=bool(associated),\n", ""),
    ("            # No column means no binding, whatever the checkbox says.\n", ""),
])
edit("alicat_console/ui/main_window.py", [
    ("        mapping.associated = False\n", ""),
])
edit("tests/test_core.py", [
    ("MappingConfig(device_id=\"ch4_main\", column=\"F\", associated=True),",
     "MappingConfig(device_id=\"ch4_main\", column=\"F\"),"),
    ("MappingConfig(device_id=\"c2h4_500\", column=\"G\", associated=True),",
     "MappingConfig(device_id=\"c2h4_500\", column=\"G\"),"),
    ("MappingConfig(device_id=\"n2_250\", column=\"H\", associated=True),",
     "MappingConfig(device_id=\"n2_250\", column=\"H\"),"),
    ("MappingConfig(device_id=\"ch4_coflow\", column=\"I\", associated=True),",
     "MappingConfig(device_id=\"ch4_coflow\", column=\"I\"),"),
    ("MappingConfig(device_id=\"a\", column=\"H\", scale=2.0, associated=True),",
     "MappingConfig(device_id=\"a\", column=\"H\", scale=2.0),"),
    ("MappingConfig(device_id=\"b\", column=\"I\", scale=1.0, associated=False),",
     "MappingConfig(device_id=\"b\", column=\"I\", scale=1.0),"),
    ("MappingConfig(device_id=\"b\", column=\"I\", scale=1.0, associated=True),",
     "MappingConfig(device_id=\"b\", column=\"I\", scale=1.0),"),
    ("MappingConfig(device_id=\"c\", column=\"J\", scale=1.0, associated=True),",
     "MappingConfig(device_id=\"c\", column=\"J\", scale=1.0),"),
    ("                          associated=True),", "                          ),"),
    ("demo = [MappingConfig(device_id=\"a\", column=\"H\", associated=True)]",
     "demo = [MappingConfig(device_id=\"a\", column=\"H\")]"),
    ("            MappingConfig(device_id=\"a\", column=\"H\", associated=False)",
     "            MappingConfig(device_id=\"a\", column=\"\")"),
])
