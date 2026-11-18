
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        state = build_device_view_state(
            self.device, snap, target, supply_warning, self.tolerance_pct,
            settle=phase,
        )"""
new = """        state = build_device_view_state(
            self.device, snap, target, supply_warning, self.tolerance_pct,
            settle=phase,
        )
        # The instrument's own nameplate rides along in the tooltip, so the
        # card can stay short without hiding what the device really is.
        if snap is not None and (snap.model or snap.serial):
            parts = [self.device.label or self.device.id]
            if snap.model:
                parts.append(f"型号 {snap.model}")
            if snap.serial:
                parts.append(f"序列号 {snap.serial}")
            if snap.firmware:
                parts.append(f"固件 {snap.firmware}")
            self.setToolTip("\\n".join(parts))"""
assert old in text, "state anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("card tooltip shows the nameplate")
