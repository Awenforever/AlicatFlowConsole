
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

# 1. width constant
anchor = "class SettingsDialog(QDialog):"
const = "DASH_VALUE_WIDTH = 76\n\n\n"
assert anchor in text
text = text.replace(anchor, const + anchor, 1)

# 2. pass snap into the row builder
old_call = """            row_widget = self._dashboard_row(
                row, device_id, text, mapping, is_bound, is_online)"""
new_call = """            row_widget = self._dashboard_row(
                row, device_id, text, mapping, is_bound, is_online, snap)"""
assert old_call in text, "call anchor"
text = text.replace(old_call, new_call, 1)

old_sig = """    def _dashboard_row(self, row: int, device_id: str, text, mapping,
                       is_bound: bool, is_online: bool) -> QWidget:"""
new_sig = """    def _dashboard_row(self, row: int, device_id: str, text, mapping,
                       is_bound: bool, is_online: bool, snap=None) -> QWidget:"""
assert old_sig in text, "sig anchor"
text = text.replace(old_sig, new_sig, 1)
p.write_text(text, encoding="utf-8")
print("dashboard row takes snapshot")
