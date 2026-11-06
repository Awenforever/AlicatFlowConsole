"""Persistent active-experiment timing statistics.

The clock starts at the first successfully applied condition for a workbook.
It runs while the workbook is being used, stops at a shut operation, and only
settles as idle one minute after that shut.  The accumulated value is keyed by
the Excel path + workbook signature so opening another workbook starts a fresh
record; restarting the application resumes the same record.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import config_path


def format_duration(seconds: float | None) -> str:
    if seconds is None or seconds <= 0:
        return "0s"
    seconds = float(seconds)
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f} min"
    if seconds < 86400:
        return f"{seconds / 3600:.2f} h"
    return f"{seconds / 86400:.1f} d"


@dataclass
class ExperimentStats:
    path: Path | None = None
    key: str = ""
    accumulated_s: float = 0.0
    applied_ids: set[str] = field(default_factory=set)
    started_at: float | None = None
    last_active_at: float | None = None
    active: bool = False
    idle_pending: bool = False

    def __post_init__(self) -> None:
        if self.path is None:
            self.path = config_path().parent / "experiment_stats.json"

    def _load_raw(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self) -> None:
        payload = {
            "key": self.key,
            "accumulated_s": round(self.accumulated_s, 3),
            "applied_ids": sorted(self.applied_ids),
            "started_at": self.started_at,
            "last_active_at": self.last_active_at,
            "active": self.active,
            "idle_pending": self.idle_pending,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
        except OSError:
            pass

    def open(self, excel_path: str, signature: str) -> bool:
        """Load stats for a workbook; return True when the workbook changed."""
        new_key = f"{excel_path}|{signature}"
        raw = self._load_raw()
        changed = bool(new_key and new_key != raw.get("key", ""))
        if new_key == self.key and self.key:
            return False
        if changed:
            self.accumulated_s = 0.0
            self.applied_ids.clear()
            self.started_at = None
            self.last_active_at = None
            self.active = False
            self.idle_pending = False
        else:
            self.accumulated_s = float(raw.get("accumulated_s", 0.0) or 0.0)
            self.applied_ids = {str(x) for x in raw.get("applied_ids", [])}
            self.started_at = raw.get("started_at")
            self.last_active_at = raw.get("last_active_at")
            self.active = bool(raw.get("active", False))
            self.idle_pending = bool(raw.get("idle_pending", False))
            # A process that disappeared without a clean shutdown is settled
            # at its last activity, never at an invented "now" interval.
            if self.active and self.last_active_at:
                self.accumulated_s += max(0.0, float(self.last_active_at)
                                          - float(self.started_at or self.last_active_at))
                self.active = False
                self.idle_pending = False
                self.started_at = None
        self.key = new_key
        self._save()
        return changed

    def record_apply(self, condition_id: str, now: float | None = None) -> None:
        now = time.time() if now is None else float(now)
        if not self.active:
            self.started_at = now
            self.active = True
        self.last_active_at = now
        self.idle_pending = False
        if condition_id:
            self.applied_ids.add(str(condition_id))
        self._save()

    def record_shut(self, now: float | None = None) -> None:
        if not self.active:
            return
        now = time.time() if now is None else float(now)
        self.last_active_at = now
        self.idle_pending = True
        self._save()

    def settle_idle(self, now: float | None = None) -> bool:
        """End the active session at the last real activity."""
        if not self.active:
            return False
        end = self.last_active_at
        if end is None:
            end = time.time() if now is None else float(now)
        self.accumulated_s += max(0.0, float(end) - float(self.started_at or end))
        self.started_at = None
        self.active = False
        self.idle_pending = False
        self._save()
        return True

    def close(self) -> None:
        """Application close ends the active interval.

        If the operator already shut the gas flow, the interval ends at that
        shut action (the one-minute quiet period is not charged).  If the app
        closes while still running, there is no invented shut time, so the
        interval ends now.
        """
        if not self.active:
            return
        if not self.idle_pending:
            self.last_active_at = time.time()
        self.settle_idle()

    def current_total(self, now: float | None = None) -> float:
        total = self.accumulated_s
        if self.active and self.started_at:
            end = self.last_active_at if self.idle_pending else (
                time.time() if now is None else float(now))
            total += max(0.0, float(end) - float(self.started_at))
        return total

    @property
    def applied_count(self) -> int:
        return len(self.applied_ids)

    @property
    def average_s(self) -> float | None:
        if not self.applied_count:
            return None
        return self.accumulated_s / self.applied_count

    def summary(self, now: float | None = None) -> str:
        total_s = self.current_total(now)
        total = format_duration(total_s)
        average = ("—" if not self.applied_count
                   else f"{format_duration(total_s / self.applied_count)}/工况")
        return f"实验 {total} · 平均 {average}"
