
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        self.cfg = dialog.cfg
        needs_reconnect = self._link_config_changed(before, self.cfg)"""
new = """        self.cfg = dialog.cfg
        self.apply_pressure_unit(getattr(self.cfg, "ui_pressure_unit", "PSIA"))
        needs_reconnect = self._link_config_changed(before, self.cfg)"""
assert old in text, "settings anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("settings now re-apply the pressure unit")
