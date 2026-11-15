
"""Replace three page builders and switch the settings combos to FlatCombo."""
from pathlib import Path

root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
target = root / "alicat_console" / "ui" / "dialogs.py"
patch = root / "tools" / "patch"
lines = target.read_text(encoding="utf-8").splitlines()

def replace_block(lines, start_prefix, end_prefix, new_text):
    start = next(i for i, l in enumerate(lines) if l.startswith(start_prefix))
    end = next(i for i, l in enumerate(lines) if i > start and l.startswith(end_prefix))
    block = new_text.splitlines()
    print(f"{start_prefix.strip()}: replacing lines {start + 1}..{end} with {len(block)}")
    return lines[:start] + block + [""] + lines[end:]

for name in ("runtime", "display", "safety"):
    new_text = (patch / f"{name}_block.py").read_text(encoding="utf-8")
    if name == "runtime":
        lines = replace_block(lines, "    def _build_runtime(", "    def _build_devices(", new_text)
    elif name == "display":
        lines = replace_block(lines, "    def _build_display(", "    def _build_safety(", new_text)
    else:
        lines = replace_block(lines, "    def _build_safety(", "    # ------------------------------------------------------------------", new_text)

text = "\n".join(lines) + "\n"
text = text.replace(
    "from .device_dialog import DeviceConfigDialog  # noqa: E402  (new modal)",
    "from .device_dialog import DeviceConfigDialog, FlatCombo  # noqa: E402",
)
text = text.replace("        self.layout_combo = QComboBox()",
                    "        self.layout_combo = FlatCombo()")
text = text.replace("        combo = QComboBox()\n        choices = list(self.available_columns)",
                    "        combo = FlatCombo()\n        choices = list(self.available_columns)")
text = text.replace("        new.safety.on_failure = self.failure_combo.currentText()",
                    '        new.safety.on_failure = str(self.failure_combo.currentData() or "shut_all")')
text = text.replace('        new.safety.hard_shut = self.hard_shut.currentText() == "是"',
                    '        new.safety.hard_shut = str(self.hard_shut.currentData()) == "yes"')
target.write_text(text, encoding="utf-8")
print("written", len(text.splitlines()), "lines")
