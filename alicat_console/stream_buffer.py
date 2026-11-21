"""A short, bounded history per device for fast reads and later plotting.

Only the last N seconds are kept: the experiment record lives in the session
CSV, this buffer exists so the window can show a trend or compute a window
statistic without touching the disk.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    t: float
    mass_flow: float | None
    setpoint: float | None
    pressure: float | None
    temperature: float | None


class StreamBuffer:
    def __init__(self, window_s: float = 60.0, max_per_device: int = 20000):
        self.window_s = float(window_s)
        self.max_per_device = int(max_per_device)
        self._series: dict[str, deque[Sample]] = {}

    def append(self, device_id: str, snapshot, clock=time.time) -> None:
        series = self._series.setdefault(
            device_id, deque(maxlen=self.max_per_device))
        series.append(Sample(
            t=clock(),
            mass_flow=getattr(snapshot, "mass_flow", None),
            setpoint=getattr(snapshot, "setpoint", None),
            pressure=getattr(snapshot, "pressure", None),
            temperature=getattr(snapshot, "temperature", None),
        ))
        self._trim(device_id, series[-1].t)

    def _trim(self, device_id: str, now: float) -> None:
        series = self._series[device_id]
        cutoff = now - self.window_s
        while series and series[0].t < cutoff:
            series.popleft()

    def tail(self, device_id: str, seconds: float | None = None) -> list[Sample]:
        series = self._series.get(device_id, ())
        if not series:
            return []
        if seconds is None:
            return list(series)
        cutoff = series[-1].t - float(seconds)
        return [s for s in series if s.t >= cutoff]

    def devices(self) -> list[str]:
        return list(self._series)

    def clear(self) -> None:
        self._series.clear()
