
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) ApplyEntry carries the bytes that were sent and the bytes that came back
p = root / "alicat_console" / "models.py"
text = p.read_text(encoding="utf-8")
old = """    status: list[str] = field(default_factory=list)
    error: str = ""
    latency_ms: float | None = None"""
new = """    status: list[str] = field(default_factory=list)
    error: str = ""
    latency_ms: float | None = None
    # Raw ASCII exchanger for this device, so a bench session can be replayed:
    # the exact command sent and the exact frame the instrument answered.
    command: str = ""
    frame: str = \"\""""
assert old in text, "ApplyEntry anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

# 2) engine fills them
p2 = root / "alicat_console" / "engine.py"
text2 = p2.read_text(encoding="utf-8")
old2 = """    def _entry(self, device: DeviceConfig, target: float, frame: Frame,
               actual_start: float | None = None) -> ApplyEntry:
        return ApplyEntry(
            device_id=device.id, label=device.label, target=target,
            readback=frame.setpoint, actual=frame.mass_flow, unit=device.unit,
            unit_id=device.unit_id, actual_start=actual_start,
            status=list(frame.status),
        )"""
new2 = """    def _entry(self, device: DeviceConfig, target: float, frame: Frame,
               actual_start: float | None = None) -> ApplyEntry:
        decimals = int(getattr(device, "decimals", 4) or 4)
        return ApplyEntry(
            device_id=device.id, label=device.label, target=target,
            readback=frame.setpoint, actual=frame.mass_flow, unit=device.unit,
            unit_id=device.unit_id, actual_start=actual_start,
            status=list(frame.status),
            command=build_setpoint(device.unit_id, target, decimals),
            frame=getattr(frame, "raw", "") or "",
        )"""
assert old2 in text2, "_entry anchor"
text2 = text2.replace(old2, new2, 1)
if "build_setpoint" not in text2.split("\n\n")[0] and "build_setpoint" not in text2[:4000]:
    text2 = text2.replace("from .protocol import (",
                          "from .protocol import (\n    build_setpoint,", 1)
p2.write_text(text2, encoding="utf-8")

# 3) csv gets the two columns
p3 = root / "alicat_console" / "session.py"
text3 = p3.read_text(encoding="utf-8")
old3 = """                "actual_start", "actual_end", "unit", "status", "error","""
new3 = """                "actual_start", "actual_end", "unit", "status", "error",
                "command", "frame","""
assert old3 in text3, "csv header anchor"
text3 = text3.replace(old3, new3, 1)
old4 = """                    "unit": entry.unit if entry else "","""
new4 = """                    "unit": entry.unit if entry else "",
                    "command": entry.command if entry else "",
                    "frame": entry.frame if entry else "","""
assert old4 in text3, "csv row anchor"
text3 = text3.replace(old4, new4, 1)
p3.write_text(text3, encoding="utf-8")
print("apply log records command + frame")
