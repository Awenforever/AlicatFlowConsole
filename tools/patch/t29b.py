from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")
old_helper = """    @staticmethod
    def _dashboard_units(snap) -> dict[str, str]:"""
new_helper = """    # Work point and latency are the two extra facts worth a dashboard column:
    # one says whether the sensor is being used in its trustworthy range, the
    # other says whether the serial link is healthy.
    def _fmt_workpoint(self, snap) -> str:
        device = next((d for d in self.cfg.devices
                       if d.id == getattr(snap, "device_id", "")), None)
        full_scale = getattr(device, "full_scale", 0.0) if device else 0.0
        if not full_scale or getattr(snap, "mass_flow", None) is None:
            return "—"
        return f"{abs(snap.mass_flow) / full_scale * 100:.0f}%"

    @staticmethod
    def _fmt_latency(snap) -> str:
        value = getattr(snap, "latency_ms", None)
        return f"{value:.0f} ms" if value else "—"

    @staticmethod
    def _dashboard_units(snap) -> dict[str, str]:"""
assert old_helper in t, "helper anchor"
t = t.replace(old_helper, new_helper, 1)
p.write_text(t, encoding="utf-8")
print("dashboard helpers added")