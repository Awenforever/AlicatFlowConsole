"""Watch each device for silence and report the gap once per episode.

A flaky unit disappears and comes back; the operator needs one line when it
goes and one when it returns, with the measured silence, not a row per poll.
"""
from __future__ import annotations

import time
from typing import Callable, Iterable


class LinkWatchdog:
    """Turn per-poll snapshots into at most two events per outage."""

    def __init__(self, threshold_s: float = 3.0,
                 clock: Callable[[], float] | None = None) -> None:
        self.threshold_s = float(threshold_s)
        self._clock = clock or time.monotonic
        self._last_seen: dict[str, float] = {}
        self._first_seen: dict[str, float] = {}
        self._offline_since: dict[str, float] = {}
        self._warned: set[str] = set()

    def observe(self, snapshots: Iterable) -> list[tuple[str, str]]:
        """Return [(level, message)] for this poll; empty when nothing changed."""
        now = self._clock()
        events: list[tuple[str, str]] = []
        for snap in snapshots:
            key = getattr(snap, "device_id", "") or ""
            if not key:
                continue
            self._first_seen.setdefault(key, now)
            if getattr(snap, "online", False):
                if key in self._offline_since:
                    gap = now - self._offline_since.pop(key)
                    self._warned.discard(key)
                    events.append(("INFO", f"设备 {self._label(snap)} 恢复应答，中断 {gap:.1f} s。"))
                self._last_seen[key] = now
                continue
            seen = self._last_seen.get(key, self._first_seen[key])
            silent = now - seen
            if silent < self.threshold_s:
                continue
            self._offline_since.setdefault(key, seen)
            if key in self._warned:
                continue
            self._warned.add(key)
            events.append(("WARN",
                           f"设备 {self._label(snap)} 已 {silent:.1f} s 无应答"
                           f"（阈值 {self.threshold_s:.0f} s）。"))
        return events

    @staticmethod
    def _label(snap) -> str:
        return str(getattr(snap, "unit_id", "") or "?")

    def forget(self, device_id: str) -> None:
        for table in (self._last_seen, self._first_seen, self._offline_since):
            table.pop(device_id, None)
        self._warned.discard(device_id)

    def reset(self) -> None:
        self._last_seen.clear()
        self._first_seen.clear()
        self._offline_since.clear()
        self._warned.clear()
