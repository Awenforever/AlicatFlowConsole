
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) models: dwell field + workbook column
m = ROOT / "alicat_console" / "models.py"
t = m.read_text(encoding="utf-8")
old = "    errors: list[str] = field(default_factory=list)\n    warnings: list[str] = field(default_factory=list)\n\n    @property\n    def display_name(self) -> str:"
new = "    errors: list[str] = field(default_factory=list)\n    warnings: list[str] = field(default_factory=list)\n    #: Seconds to hold this condition before the next one (Excel column).\n    dwell_seconds: float | None = None\n\n    @property\n    def display_name(self) -> str:"
assert old in t
t = t.replace(old, new, 1)
old2 = "    max_by_device: dict[str, float] = field(default_factory=dict)\n    stats: dict[str, Any] = field(default_factory=dict)"
new2 = ("    max_by_device: dict[str, float] = field(default_factory=dict)\n"
        "    stats: dict[str, Any] = field(default_factory=dict)\n"
        "    #: Header of the column that supplies each condition's dwell time.\n"
        "    dwell_column: str = \"\"")
assert old2 in t
t = t.replace(old2, new2, 1)
m.write_text(t, encoding="utf-8")

# 2) dwell module
(ROOT / "alicat_console" / "dwell.py").write_text('''"""Hold-time column and per-condition steady-state summaries.

An experiment row is only useful once the flow has settled.  The Excel sheet
can carry a hold column; this module finds it, reads one row's seconds, and
accumulates the readings observed during the hold so the report can quote a
mean instead of a single sample taken mid-transient.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

#: Header words that mean "hold this condition for N seconds".
DWELL_TOKENS = (
    "保温", "保持", "稳定", "稳态", "采样", "停留", "计时",
    "hold", "dwell", "sample", "settle", "steady", "duration",
)
_SECONDS_HINTS = ("秒", "s", "sec", "secs", "second", "seconds")


def _normalize(header: str) -> str:
    return re.sub(r"\\s+", "", str(header or "")).lower()


def find_dwell_column(headers: list[str]) -> str:
    """Return the header that looks like a hold-time column, or ""."""
    for header in headers:
        text = _normalize(header)
        if not text:
            continue
        if any(token in text for token in DWELL_TOKENS):
            return str(header)
    return ""


def parse_dwell_seconds(value) -> float | None:
    """Turn a cell into seconds; accepts "30", "30s", "30 秒", "1:30"."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        seconds = float(value)
        return seconds if math.isfinite(seconds) and seconds >= 0 else None
    text = str(value).strip()
    if not text:
        return None
    clock = re.fullmatch(r"(\\d{1,3}):(\\d{2})(?::(\\d{2}))?", text)
    if clock:
        parts = [int(p) for p in clock.groups() if p is not None]
        if len(parts) == 2:
            return parts[0] * 60 + parts[1]
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    match = re.search(r"[-+]?\\d+(?:\\.\\d+)?", text)
    if not match:
        return None
    seconds = float(match.group(0))
    return seconds if math.isfinite(seconds) and seconds >= 0 else None


@dataclass
class DeviceWindow:
    """Readings collected for one device during one hold."""

    device_id: str
    unit_id: str = ""
    unit: str = ""
    target: float | None = None
    values: list[float] = field(default_factory=list)
    setpoints: list[float] = field(default_factory=list)

    def add(self, actual, setpoint=None) -> None:
        if actual is not None and math.isfinite(float(actual)):
            self.values.append(float(actual))
        if setpoint is not None and math.isfinite(float(setpoint)):
            self.setpoints.append(float(setpoint))

    @property
    def count(self) -> int:
        return len(self.values)

    def summary(self) -> dict:
        if not self.values:
            return {}
        values = self.values
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        setpoint_mean = (sum(self.setpoints) / len(self.setpoints)
                         if self.setpoints else None)
        deviation = None
        if self.target is not None and self.target != 0:
            deviation = (mean - self.target) / self.target * 100.0
        return {
            "mean": round(mean, 6),
            "min": round(min(values), 6),
            "max": round(max(values), 6),
            "std": round(math.sqrt(variance), 6),
            "setpoint_mean": (round(setpoint_mean, 6)
                              if setpoint_mean is not None else ""),
            "deviation_pct": (round(deviation, 4)
                              if deviation is not None else ""),
            "samples": len(values),
        }


class SummaryRecorder:
    """Accumulate one hold window across every device."""

    def __init__(self, condition_name: str, seconds: float):
        self.condition_name = condition_name
        self.seconds = float(seconds)
        self.started = 0.0
        self.finished: float | None = None
        self.windows: dict[str, DeviceWindow] = {}

    def window(self, device_id: str, unit_id: str = "", unit: str = "",
               target: float | None = None) -> DeviceWindow:
        found = self.windows.get(device_id)
        if found is None:
            found = DeviceWindow(device_id, unit_id, unit, target)
            self.windows[device_id] = found
        elif target is not None:
            found.target = target
        return found

    def add_sample(self, device_id: str, actual, setpoint=None, unit_id="",
                   unit="", target=None) -> None:
        self.window(device_id, unit_id, unit, target).add(actual, setpoint)

    def rows(self) -> list[dict]:
        out: list[dict] = []
        for window in self.windows.values():
            summary = window.summary()
            if not summary:
                continue
            out.append({
                "condition": self.condition_name,
                "device_id": window.device_id,
                "unit_id": window.unit_id,
                "unit": window.unit,
                "target": (window.target if window.target is not None else ""),
                **summary,
            })
        return out
''', encoding="utf-8")
print("models + dwell module done")
