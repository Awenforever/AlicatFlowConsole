"""Per-run CSV and raw serial logging."""
from __future__ import annotations

import csv
import json
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import logs_dir
from .models import ApplyResult, DeviceSnapshot


class SessionLogger:
    def __init__(self, session_name: str | None = None):
        stamp = session_name or datetime.now().strftime("%Y%m%d-%H%M%S")
        self.dir = logs_dir() / stamp
        self.dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.dir / "events.csv"
        self.measurements_path = self.dir / "measurements.csv"
        self.raw_path = self.dir / "raw_serial.log"
        self.ui_path = self.dir / "ui.log"
        self.apply_path = self.dir / "apply_log.csv"
        self.summary_path = self.dir / "condition_summary.csv"
        self._lock = threading.RLock()
        self._events = self.events_path.open("w", newline="", encoding="utf-8-sig")
        self._measurements = self.measurements_path.open("w", newline="", encoding="utf-8-sig")
        self._raw = self.raw_path.open("w", encoding="utf-8")
        self._ui = self.ui_path.open("w", encoding="utf-8")
        self._apply = self.apply_path.open("w", newline="", encoding="utf-8-sig")
        self._summary = self.summary_path.open("w", newline="", encoding="utf-8-sig")
        self._event_writer = csv.DictWriter(
            self._events,
            fieldnames=["timestamp", "level", "condition", "device", "message"],
        )
        self._measurement_writer = csv.DictWriter(
            self._measurements,
            fieldnames=[
                "timestamp", "condition", "device_id", "unit_id", "online",
                "setpoint", "mass_flow", "volumetric_flow", "pressure",
                "temperature", "gas", "status", "error", "latency_ms",
            ],
        )
        self._apply_writer = csv.DictWriter(
            self._apply,
            fieldnames=[
                "timestamp", "condition", "duration_ms", "skew_ms", "success",
                "message", "device_id", "unit_id", "label", "target", "readback",
                "actual_start", "actual_end", "unit", "status", "error",
                "command", "frame",
            ],
        )
        self._summary_writer = csv.DictWriter(
            self._summary,
            fieldnames=[
                "timestamp", "condition", "device_id", "unit_id", "unit",
                "target", "mean", "min", "max", "std", "setpoint_mean",
                "deviation_pct", "samples", "window_s",
            ],
        )
        self._measurement_fields = list(self._measurement_writer.fieldnames)
        self._event_writer.writeheader()
        self._measurement_writer.writeheader()
        self._apply_writer.writeheader()
        self._summary_writer.writeheader()
        self._events.flush()
        self._apply.flush()
        self._summary.flush()
        self._closed = False
        # A week-long run used to produce gigabytes: measurements grow at
        # ~60 KB/min and raw frames at ~110 KB/min.  Each file rolls to
        # .1 and then .2 instead of growing without a ceiling.
        self.MAX_MEASUREMENT_BYTES = 100 * 1024 * 1024
        self.MAX_RAW_BYTES = 50 * 1024 * 1024
        self.MAX_EVENT_BYTES = 20 * 1024 * 1024
        self._rolled = {"measurements": 0, "raw": 0, "events": 0}

    def event(self, level: str, message: str, condition: str = "",
              device: str = "") -> None:
        with self._lock:
            if self._closed:
                return
            self._event_writer.writerow({
                "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                "level": level,
                "condition": condition,
                "device": device,
                "message": message.replace("\n", " ")[:2000],
            })
            self._events.flush()

    def ui_log(self, level: str, message: str, stamp: str | None = None) -> None:
        """Write exactly the plain text line shown in the UI log."""
        with self._lock:
            if self._closed:
                return
            stamp = stamp or datetime.now().strftime("%H:%M:%S")
            line = f"[{stamp}] {level.upper()} {message.replace(chr(10), ' ')}"
            self._ui.write(line + "\n")
            self._ui.flush()

    def _roll_measurements(self) -> None:
        if self._measurements.tell() < self.MAX_MEASUREMENT_BYTES:
            return
        self._rotate(self._measurements, self.measurements_path, "measurements")
        self._measurements = self.measurements_path.open(
            "w", newline="", encoding="utf-8-sig")
        self._measurement_writer = csv.DictWriter(
            self._measurements, fieldnames=self._measurement_fields)
        self._measurement_writer.writeheader()

    def _roll_raw(self) -> None:
        if self._raw.tell() < self.MAX_RAW_BYTES:
            return
        self._rotate(self._raw, self.raw_path, "raw")
        self._raw = self.raw_path.open("w", encoding="utf-8")

    def _rotate(self, handle, path: Path, kind: str) -> None:
        generation = self._rolled.get(kind, 0) + 1
        self._rolled[kind] = generation
        self.KEEP_GENERATIONS = 3
        try:
            handle.close()
            path.replace(path.with_name(f"{path.stem}.{generation}{path.suffix}"))
            stale = generation - self.KEEP_GENERATIONS
            if stale > 0:
                old_file = path.with_name(f"{path.stem}.{stale}{path.suffix}")
                if old_file.exists():
                    old_file.unlink()
        except Exception:
            pass
    def apply_result(self, result: ApplyResult) -> None:
        """Clean run log: one row per device for each applied condition."""
        with self._lock:
            if self._closed:
                return
            condition = result.condition.display_name if result.condition else ""
            ts = result.timestamp or datetime.now().isoformat(timespec="milliseconds")
            entries = result.entries or [None]
            for entry in entries:
                self._apply_writer.writerow({
                    "timestamp": ts,
                    "condition": condition,
                    "duration_ms": f"{result.duration_ms:.1f}",
                    "skew_ms": "" if result.skew_ms is None else f"{result.skew_ms:.1f}",
                    "success": "1" if result.success else "0",
                    "message": result.message,
                    "device_id": entry.device_id if entry else "",
                    "unit_id": entry.unit_id if entry else "",
                    "label": entry.label if entry else "",
                    "target": entry.target if entry else "",
                    "readback": entry.readback if entry else "",
                    "actual_start": entry.actual_start if entry else "",
                    "actual_end": entry.actual if entry else "",
                    "unit": entry.unit if entry else "",
                    "command": entry.command if entry else "",
                    "frame": entry.frame if entry else "",
                    "status": "|".join(entry.status) if entry else "",
                    "error": entry.error if entry else "",
                })
            self._apply.flush()

    def measurement(self, condition: str, snap: DeviceSnapshot) -> None:
        with self._lock:
            if self._closed:
                return
            self._roll_measurements()
            self._measurement_writer.writerow({
                "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                "condition": condition,
                "device_id": snap.device_id,
                "unit_id": snap.unit_id,
                "online": snap.online,
                "setpoint": snap.setpoint,
                "mass_flow": snap.mass_flow,
                "volumetric_flow": snap.volumetric_flow,
                "pressure": snap.pressure,
                "temperature": snap.temperature,
                "gas": snap.gas,
                "status": "|".join(snap.status),
                "error": snap.error,
                "latency_ms": f"{snap.latency_ms:.1f}" if snap.latency_ms is not None else "",
            })
            self._measurements.flush()

    def raw(self, port_id: str, direction: str, text: str) -> None:
        with self._lock:
            if self._closed:
                return
            self._roll_raw()
            self._raw.write(
                f"{datetime.now().isoformat(timespec='milliseconds')} "
                f"[{port_id}] {direction} {text!r}\n"
            )
            self._raw.flush()

    def write_session_meta(self, data: dict[str, Any]) -> None:
        with self._lock:
            (self.dir / "session.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )

    def condition_summary(self, condition: str, rows: list[dict],
                          window_s: float) -> None:
        """One row per device: what the flow did while the condition held."""
        with self._lock:
            if self._closed:
                return
            stamp = datetime.now().isoformat(timespec="milliseconds")
            for row in rows:
                self._summary_writer.writerow({
                    "timestamp": stamp,
                    "condition": condition,
                    "device_id": row.get("device_id", ""),
                    "unit_id": row.get("unit_id", ""),
                    "unit": row.get("unit", ""),
                    "target": row.get("target", ""),
                    "mean": row.get("mean", ""),
                    "min": row.get("min", ""),
                    "max": row.get("max", ""),
                    "std": row.get("std", ""),
                    "setpoint_mean": row.get("setpoint_mean", ""),
                    "deviation_pct": row.get("deviation_pct", ""),
                    "samples": row.get("samples", ""),
                    "window_s": round(float(window_s), 3),
                })
            self._summary.flush()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            for handle in (self._events, self._measurements, self._raw,
                           self._ui, self._apply, self._summary):
                try:
                    handle.close()
                except Exception:
                    pass
