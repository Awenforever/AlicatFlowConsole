
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """    def _update_list(self, state, snap: DeviceSnapshot | None) -> None:
        self.alert.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)"""
new = """    def _update_list(self, state, snap: DeviceSnapshot | None) -> None:
        self.alert.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        # The unit follows the same source the grid paints with.  It used to be
        # frozen at construction, so after a readback changed it the list said
        # sccm while the tile said slpm for the same device.
        unit = self.display_unit()
        if self.unit is not None and self.unit.text() != unit:
            self.unit.setText(unit)
        button = getattr(self, "setpoint_unit", None)
        if isinstance(button, UnitButton) and button.text() != unit:
            button.setText(unit)"""
assert old in text, "update_list anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("list units follow display_unit")
