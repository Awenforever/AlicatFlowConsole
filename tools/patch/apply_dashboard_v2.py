
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
target = root / "alicat_console" / "ui" / "dialogs.py"
text = target.read_text(encoding="utf-8")
start = text.index("    def _build_dashboard(self) -> QFrame:")
end = text.index("    def _edit_device(self, device_id: str) -> None:")
block = (root / "tools" / "patch" / "dashboard_v2.py").read_text(encoding="utf-8")
target.write_text(text[:start] + block + text[end:], encoding="utf-8")
print("dashboard replaced;", len(target.read_text(encoding='utf-8').splitlines()), "lines")
