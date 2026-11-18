
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """            if not snap or not snap.online:
                self.supply_monitor.reset(device.id)
                warning = None"""
new = """            # Tell the operator where to fix a missing bore, once per session,
            # instead of nagging on every poll.
            if snap and snap.online and device.pipe_diameter_mm <= 0:
                noticed = getattr(self, "_bore_noticed", None)
                if noticed is None:
                    noticed = self._bore_noticed = set()
                if device.id not in noticed:
                    flowing = (snap.mass_flow is not None
                               and device.full_scale > 0
                               and abs(snap.mass_flow) > 0.005 * device.full_scale)
                    if flowing:
                        noticed.add(device.id)
                        self._append_log(
                            "INFO",
                            f"{device.label}: 管径未配置，流速/雷诺数暂不可用；"
                            "在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。",
                        )
            if not snap or not snap.online:
                self.supply_monitor.reset(device.id)
                warning = None"""
assert old in text, "supply loop anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("bore hint logged once per session")
