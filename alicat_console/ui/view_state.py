"""Pure presentation state shared by list and grid device views.

No Qt imports: this module is safe to test headlessly and keeps the exact
numbers/decisions used by both views in one place.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..models import Condition, DeviceConfig, DeviceSnapshot
from ..physics import (flow_unit_pair, noise_pct, physics_hint,
                       workpoint_pct)
from ..units import (FLOW_TO_SCCM, format_pressure,
                    normalize_unit, split_gauge)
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
    # One table, in units.py: this used to be a local five-entry copy that
    # silently dropped velocity for NCCM / MLPM / NLPM / SLM / SCMH.
    sccm_per_unit = FLOW_TO_SCCM.get(normalize_unit(unit))
    if not sccm_per_unit:
        return None
    # 1 SCCM = 1 cm^3/min = 1e-6 m^3 / 60 s.
    factor = sccm_per_unit * 1e-6 / 60.0
    radius_m = pipe_diameter_mm / 2000.0
    area = math.pi * radius_m * radius_m
    if area <= 0:
        return None
    return abs(volumetric) * factor / area


SETTLE_SECONDS = 3.0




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
    # Gas has not been written to the device yet (neutral, not an alarm).
    gas_note: str = ""
    # Derived physics for the card's reserved strip (empty when not flowing).
    physics_hint: str = ""
    # True when the strip carries a problem, not just information.
    physics_warning: bool = False
    # Gauge pressure (kPa, against the captured zero) and the absolute reading
    # that goes in the tooltip.
    gauge_text: str = ""
    gauge_sign: str = ""
    absolute_text: str = ""


# A reading this far off mid-range is worth mentioning once, quietly.
WORKPOINT_LOW_PCT = 5.0
WORKPOINT_HIGH_PCT = 95.0
NOISE_WARN_PCT = 1.0


class SettleTracker:
    """Tell a normal approach apart from a loop that is running away.

    A setpoint change opens a settle window.  Inside it the reading is
    *supposed* to be far from target, so a large deviation is not a fault.
    A deviation that grows again, or that stops making progress for a whole
    window, is a fault and is reported as soon as it is seen.
    """

    def __init__(self, settle_s: float = SETTLE_SECONDS):
        self.settle_s = settle_s
        self._setpoint: Any = object()
        self._best: float | None = None
        self._prev: float | None = None
        self._improved_at = 0.0
        self.phase = "unknown"

    def update(self, now: float, setpoint: float | None,
               deviation: float | None, tolerance: float) -> str:
        if deviation is None:
            self._setpoint = setpoint
            self._best = self._prev = None
            self._improved_at = now
            self.phase = "unknown"
            return self.phase
        if setpoint != self._setpoint:
            self._setpoint = setpoint
            self._best = self._prev = deviation
            self._improved_at = now
            self.phase = "settling"
            return self.phase
        if deviation <= tolerance:
            self._best = self._prev = deviation
            self._improved_at = now
            self.phase = "converged"
            return self.phase
        best = deviation if self._best is None else min(self._best, deviation)
        if self._prev is not None and deviation > best * 1.15 + tolerance:
            # Overshoot or run-away: moving away from target, not towards it.
            self.phase = "diverging"
        elif self._prev is not None and deviation < self._prev * 0.999:
            self.phase = "settling"          # still climbing towards target
            self._improved_at = now
        elif now - self._improved_at > self.settle_s:
            self.phase = "failed"            # stalled well outside tolerance
        else:
            self.phase = "settling"
        self._best = best
        self._prev = deviation
        return self.phase


def build_device_view_state(device: DeviceConfig,
                            snap: DeviceSnapshot | None,
                            target: float | None = None,
                            supply_warning=None,
                            tolerance_pct: float = 2.0,
                            settle: str = "",
                            recent: list[float] | None = None) -> DeviceViewState:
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
    # While the reading is still climbing towards a fresh setpoint the large
    # deviation is expected; reporting it would flag every single apply.
    settling = settle == "settling"
    mismatch = bool(snap.online and snap.gas and device.gas
                    and not gas_matches(device.gas, snap.gas))
    critical = bool(snap.critical_status)
    alarms: list[str] = []
    # The expectation is a setpoint, not a measurement: "期望 N2 / 设备配置 Air"
    # simply means the gas has not been written yet (or was just written and the
    # next poll has not landed).  Treating that as an alarm would make a gas
    # change impossible, so it is a neutral note; the real gate is preflight,
    # which refuses to apply a condition while the device reports another gas.
    gas_note = ""
    if mismatch:
        gas_note = (f"设备气体 {snap.gas}，期望 {device.gas}"
                    "（可写入同步，未同步前不允许应用工况）")
    if critical:
        alarms.append("设备故障：" + ", ".join(snap.critical_status))
    if snap.online and snap.error:
        alarms.append("通讯异常：" + snap.error)
    # One deviation statement, computed once: the grid tile shows this and
    # nothing else, and a supply alarm must never hide the number behind it.
    deviation_line = ""
    if dev is not None:
        if dev > tolerance_pct:
            deviation_line = f"流量偏差 {dev:.1f}%（超出 ±{tolerance_pct:g}%）"
        else:
            deviation_line = f"流量偏差 {dev:.1f}%（±{tolerance_pct:g}% 内）"
    # Every non-ok tone needs a line of text behind it: the badge alone used
    # to say "告警" with nothing in the card or the log saying why.
    if dev is not None and dev > tolerance_pct and not settling:
        alarms.append(deviation_line)
    if supply_warning is not None:
        alarms.append("疑似供气异常：" + supply_warning.text)
        # A supply fault is about the pressure behind the loop; the flow
        # deviation is still the number the operator acts on, so it rides
        # along even when the reading is still settling.
        if deviation_line and deviation_line not in alarms:
            alarms.append(deviation_line)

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
        elif settling:
            flow_state = "settling"
        elif dev <= limit:
            flow_state = "drift"
        else:
            flow_state = "alarm"
        # A gas difference is not an error: it is the normal state before the
        # gas is written, and preflight is what refuses to apply.  It shows as
        # an "info" tone with the note, never as a red alarm.
        tone = "error" if (critical or snap.error
                           or flow_state == "alarm") else (
            "warn" if (supply_warning is not None or flow_state == "drift"
                       or (flow_state == "settling" and dev is not None
                           and dev > limit)) else "ok"
        )
        if mismatch:
            text = "气体待同步"
        elif critical:
            text = "设备故障"
        elif snap.error:
            text = "通讯异常"
        elif flow_state == "settling":
            # A large overshoot is expected right after an apply, but hiding it
            # entirely left a red dial with no explanation.  Small settling
            # deviations stay quiet; a large one says so on the badge.
            text = "调整中"
            if dev is not None and dev > limit:
                text = f"调整中 · 偏差 {dev:.0f}%"
        elif flow_state == "alarm":
            text = f"流量异常 {dev:.0f}%"
        else:
            text = "在线"
    warnings: list[str] = []
    hint = ""
    if snap.online:
        # Two readings decide whether a number can be trusted at all: where it
        # sits in the range, and how much it wobbles.  Both stay silent while
        # they are fine, so the strip is not permanently occupied.
        point = workpoint_pct(snap.mass_flow, device.full_scale)
        flowing = point is not None and point > 0.05
        if flowing and point < WORKPOINT_LOW_PCT:
            warnings.append(f"工作点 {point:.0f}%FS 偏低")
        elif flowing and point > WORKPOINT_HIGH_PCT:
            warnings.append(f"工作点 {point:.0f}%FS 偏高")
        spread = noise_pct(recent or [], device.full_scale)
        if flowing and spread is not None and spread > NOISE_WARN_PCT:
            warnings.append(f"波动 ±{spread:.1f}%FS")
        if flowing and device.pipe_diameter_mm <= 0:
            # The bore cannot be guessed; without it velocity, Reynolds and
            # Mach are simply unavailable.
            warnings.append("需填管径")
    if snap.online:
        table = getattr(snap, "data_table", None) or {}
        volumetric_entry = (table.get("volumetric") or table.get("volu flow")
                            or {})
        mass_entry = (table.get("mass") or table.get("mass flow") or {})
        pair = flow_unit_pair(
            mass_entry.get("unit", "") or device.unit,
            volumetric_entry.get("unit", ""),
        )
        hint, hint_warning = physics_hint(
            snap.gas or device.gas or "", snap.mass_flow, snap.volumetric_flow,
            snap.pressure, snap.temperature, device.pipe_diameter_mm,
            device.full_scale,
            velocity_mps(snap.volumetric_flow, device.unit,
                         device.pipe_diameter_mm),
            unit_pair=pair,
        )
    else:
        hint_warning = False
    gauge_sign, gauge_value = split_gauge(snap.pressure, snap.gauge_zero)
    absolute_text = format_pressure(snap.pressure, "kPa")
    if warnings:
        # Warnings outrank the running-point note: they change what the reading
        # means, the note only describes it.
        hint = " · ".join(warnings + ([hint] if hint else []))
    return DeviceViewState(
        gas_note=gas_note,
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
        physics_hint=hint,
        physics_warning=bool(warnings) or hint_warning,
        gauge_text=gauge_value,
        gauge_sign=gauge_sign,
        absolute_text=absolute_text,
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