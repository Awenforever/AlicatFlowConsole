"""Pure presentation state shared by list and grid device views.

No Qt imports: this module is safe to test headlessly and keeps the exact
numbers/decisions used by both views in one place.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from ..models import Condition, DeviceConfig, DeviceSnapshot
from ..protocol import gas_matches


ROLE_LABELS = {
    "fuel": "燃料",
    "diluent": "稀释气",
    "coflow": "伴流气体",
    "unknown": "未分类",
}


def velocity_mps(volumetric: float | None, unit: str,
                 pipe_diameter_mm: float) -> float | None:
    """Standard volumetric flow / pipe area, in m/s."""
    if volumetric is None or pipe_diameter_mm <= 0:
        return None
    factors = {
        "SCCM": 1e-6 / 60.0,
        "CCM": 1e-6 / 60.0,
        "SLPM": 1e-3 / 60.0,
        "LPM": 1e-3 / 60.0,
        "CMM": 1.0 / 60.0,
    }
    factor = factors.get((unit or "").strip().upper())
    if factor is None:
        return None
    radius_m = pipe_diameter_mm / 2000.0
    area = math.pi * radius_m * radius_m
    if area <= 0:
        return None
    return abs(volumetric) * factor / area


def deviation_pct(device: DeviceConfig, snap: DeviceSnapshot | None) -> float | None:
    if snap is None or snap.mass_flow is None or snap.setpoint is None:
        return None
    if abs(snap.setpoint) < 1e-12:
        return abs(snap.mass_flow) / max(device.full_scale, 1e-9) * 100.0
    return abs(snap.mass_flow - snap.setpoint) / abs(snap.setpoint) * 100.0


@dataclass(frozen=True)
class DeviceViewState:
    device_id: str
    role: str
    role_label: str
    online: bool
    connection: str  # online | reconnecting | offline
    setpoint: float | None
    actual: float | None
    pressure: float | None
    temperature: float | None
    volumetric: float | None
    velocity: float | None
    deviation_pct: float | None
    flow_state: str  # stable | drift | alarm | unknown
    status_text: str
    status_tone: str  # ok | warn | error | muted | connecting
    alarms: tuple[str, ...] = ()
    warning_text: str = ""
    supply_warning: Any = None
    stale: bool = False


def build_device_view_state(device: DeviceConfig,
                            snap: DeviceSnapshot | None,
                            target: float | None = None,
                            supply_warning=None,
                            tolerance_pct: float = 2.0) -> DeviceViewState:
    """Build one state object for both cards without changing core math."""
    role = (device.role or "unknown").strip().lower()
    if role not in ROLE_LABELS:
        role = "unknown"
    if snap is None:
        return DeviceViewState(
            device_id=device.id, role=role, role_label=ROLE_LABELS[role],
            online=False, connection="offline", setpoint=None, actual=None,
            pressure=None, temperature=None, volumetric=None, velocity=None,
            deviation_pct=None, flow_state="unknown", status_text="离线",
            status_tone="muted", warning_text="",
        )
    dev = deviation_pct(device, snap)
    limit = max(8.0, tolerance_pct * 2.0)
    mismatch = bool(snap.online and snap.gas and device.gas
                    and not gas_matches(device.gas, snap.gas))
    critical = bool(snap.critical_status)
    alarms: list[str] = []
    if mismatch:
        alarms.append(f"气体不一致：配置 {device.gas} / 回读 {snap.gas}")
    if critical:
        alarms.append("设备故障：" + ", ".join(snap.critical_status))
    if snap.online and snap.error:
        alarms.append("通讯异常：" + snap.error)
    if dev is not None and dev > limit:
        alarms.append(f"流量偏差 {dev:.1f}%")
    if supply_warning is not None:
        alarms.append("疑似供气异常：" + supply_warning.text)

    if not snap.online:
        flow_state = "unknown"
        tone = "connecting" if snap.retry_count else "muted"
        text = "重连中" if snap.retry_count else "离线"
        if snap.error and not snap.retry_count:
            text = "离线：" + snap.error
    else:
        if dev is None:
            flow_state = "unknown"
        elif dev <= tolerance_pct:
            flow_state = "stable"
        elif dev <= limit:
            flow_state = "drift"
        else:
            flow_state = "alarm"
        tone = "error" if mismatch or critical or snap.error or flow_state == "alarm" else (
            "warn" if supply_warning is not None or flow_state == "drift" else "ok"
        )
        if mismatch:
            text = "气体不一致"
        elif critical:
            text = "设备故障"
        elif snap.error:
            text = "通讯异常"
        elif flow_state == "alarm":
            text = f"流量异常 {dev:.0f}%"
        else:
            text = "在线"
    return DeviceViewState(
        device_id=device.id, role=role, role_label=ROLE_LABELS[role],
        online=bool(snap.online), connection=(
            "online" if snap.online else ("reconnecting" if snap.retry_count else "offline")
        ),
        setpoint=snap.setpoint, actual=snap.mass_flow, pressure=snap.pressure,
        temperature=snap.temperature, volumetric=snap.volumetric_flow,
        velocity=velocity_mps(snap.volumetric_flow, device.unit,
                              device.pipe_diameter_mm),
        deviation_pct=dev, flow_state=flow_state, status_text=text,
        status_tone=tone, alarms=tuple(alarms),
        warning_text=("疑似供气异常：" + supply_warning.text
                      if supply_warning is not None else ""),
        supply_warning=supply_warning,
    )


@dataclass(frozen=True)
class ConditionStatus:
    key: str
    label: str
    tone: str  # pending | running | applied | history | shut | error | warn


def condition_status(cond: Condition, index: int, *, current: int | None,
                     applied: int | None, history: set[int] | None,
                     executing: int | None, state: str,
                     supply_warning: bool = False,
                     read_only: bool = False) -> ConditionStatus:
    """Map existing state without inventing a completed-experiment signal."""
    if executing is not None and index == executing:
        return ConditionStatus("running", "执行中", "running")
    if applied is not None and index == applied:
        if state == "shut":
            return ConditionStatus("shut", "已归零", "shut")
        return ConditionStatus("applied", "已应用", "applied")
    if history and index in history:
        return ConditionStatus("history", "已执行", "history")
    if read_only and current is not None and index == current:
        return ConditionStatus("pending", "只读预览", "pending")
    return ConditionStatus("pending", "待执行", "pending")


def format_measurement(value: float | None) -> str:
    """Display-only precision; underlying values stay untouched."""
    if value is None:
        return "—"
    if abs(value) >= 1:
        return f"{value:.3f}"
    if abs(value) >= 0.1:
        return f"{value:.4f}".rstrip("0").rstrip(".")
    if abs(value) == 0:
        return "0"
    return f"{value:.6f}".rstrip("0").rstrip(".")
