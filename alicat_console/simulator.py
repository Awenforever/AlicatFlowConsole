"""In-process Alicat simulator used by Demo mode and the test suite."""
from __future__ import annotations

import math
import random
import threading
import time
from dataclasses import dataclass, field

from .models import DeviceConfig, Frame
from .protocol import (
    DeviceRejectedError, build_cancel_hold, build_control_variable,
    build_firmware, build_hold_closed, build_poll, build_setpoint, build_default_unit,
    build_setpoint_query, build_shut, format_frame, parse_frame,
)
from .errors import ReadOnlyViolation, TransportError


@dataclass
class FakeDevice:
    cfg: DeviceConfig
    unit_label: str = "SCCM"
    pressure: float = 101.3
    temperature: float = 24.0
    volumetric: float = 0.0
    mass: float = 0.0
    setpoint: float = 0.0
    gas: str = ""
    online: bool = True
    hold_closed: bool = False
    status: list[str] = field(default_factory=list)
    firmware: str = "10v05"
    control_variable: int = 37
    fail_commands: int = 0
    supply_factor: float = 1.0
    latency_s: float = 0.012
    anomaly_rate: float = 0.0     # excursions per second; 0 = perfectly calm
    rng: random.Random = field(default_factory=random.Random)
    _excursion_factor: float = 1.0
    _excursion_target: float = 1.0
    _excursion_until: float = 0.0
    _spike_prob: float = 0.0

    def __post_init__(self) -> None:
        if not self.gas:
            self.gas = self.cfg.gas or "Air"
        # Report the unit the device is configured with.  A hardcoded SCCM made
        # every SLPM device fail the preflight check in demo mode and made
        # --self-test fail with "设备单位 SCCM 与列单位 SLPM 不一致".
        configured = (self.cfg.unit or "").strip().upper()
        if configured:
            self.unit_label = configured

    def _check(self) -> None:
        if not self.online:
            raise TransportError(f"模拟设备 {self.cfg.unit_id} 离线")
        if self.fail_commands > 0:
            self.fail_commands -= 1
            raise TransportError(f"模拟设备 {self.cfg.unit_id} 超时/丢包")
        if self.latency_s:
            time.sleep(self.latency_s)

    def _frame(self) -> str:
        now = time.monotonic()
        dt = max(0.0, min(2.0, now - getattr(self, '_last_frame_t', now)))
        self._last_frame_t = now
        target = 0.0 if self.hold_closed else self.setpoint * self.supply_factor
        if dt > 0:
            self.mass += (target - self.mass) * (1.0 - math.exp(-dt / 0.30))
        else:
            self.mass = target
        actual = self.mass
        factor = self._next_anomaly(now)
        # A little measurement noise makes the UI look realistic, but keep
        # the setpoint field exact for verification.
        measured = (actual * (0.995 + 0.01 * self.rng.random()) * factor
                    if actual else 0.0)
        vol = measured
        status = list(self.status)
        if self.hold_closed:
            status.append("HLD")
        return format_frame(
            self.cfg.unit_id, self.pressure, self.temperature, vol,
            measured, self.setpoint, self.gas, status,
        )

    def _next_anomaly(self, now: float) -> float:
        """Inject the excursions a real rig produces, for demo purposes.

        Two shapes: a sustained offset that lasts a few seconds (reads as
        异常, or as 告警 when it is large) and a single-frame spike (the
        transient bad value an operator sees during a switching transient).
        """
        if self.anomaly_rate <= 0.0:
            return 1.0
        if self._excursion_target == 1.0 and self.rng.random() < self.anomaly_rate * 0.2:
            severe = self.rng.random() < 0.35
            scale = (self.rng.uniform(1.35, 1.70) if severe
                     else self.rng.uniform(1.12, 1.28))
            if self.rng.random() < 0.5:
                scale = 1.0 / scale
            self._excursion_target = scale
            self._excursion_until = now + self.rng.uniform(18.0, 30.0)
        if now >= self._excursion_until:
            self._excursion_target = 1.0
        # Ease toward the excursion over about a second so the operator can
        # actually see it happen instead of finding a value already changed.
        self._excursion_factor += (self._excursion_target - self._excursion_factor) * 0.22
        if abs(self._excursion_target - self._excursion_factor) < 0.002:
            self._excursion_factor = self._excursion_target
        factor = self._excursion_factor
        if self.rng.random() < 0.004:            # one poll, then normal again
            factor *= self.rng.uniform(0.40, 0.60)
        return factor

    def command(self, command: str) -> str:
        self._check()
        cmd = command.strip()
        unit = self.cfg.unit_id.upper()
        if not cmd.upper().startswith(unit):
            raise TransportError(f"模拟设备 {unit} 收到其他地址命令：{cmd!r}")
        rest = cmd[len(unit):].strip()
        upper = rest.upper()

        if not rest:
            return self._frame()
        if upper == "?":
            return "?"
        if upper.startswith("S"):
            try:
                value = float(rest[1:].strip())
            except ValueError as exc:
                raise DeviceRejectedError("无效 setpoint") from exc
            if value < 0:
                raise DeviceRejectedError("负 setpoint 被拒绝")
            self.setpoint = value
            self.hold_closed = False
            return self._frame()
        if upper == "C":
            self.hold_closed = False
            if "HLD" in self.status:
                self.status.remove("HLD")
            return self._frame()
        if upper == "HC":
            self.hold_closed = True
            return self._frame()
        if upper == "VE":
            return f"{unit} {self.firmware}"
        if upper == "LV":
            return f"{unit} {self.control_variable}"
        if upper == "LS":
            return f"{unit} {self.setpoint:.4f} {self.setpoint:.4f} 0 {self.unit_label}"
        if upper.startswith("FPS 1 0 0 "):
            from .units import ASCII_MASS_UNIT_IDS

            parts = rest.split()
            code = int(parts[-1])
            label = next((k for k, v in ASCII_MASS_UNIT_IDS.items()
                          if v == code), None)
            if label is None:
                raise DeviceRejectedError(f"模拟设备不支持单位编号 {code}")
            self.unit_label = label
            return self._frame()
        if upper.startswith("$$"):
            # Advanced (GP) commands: gas cannot be changed on this firmware.
            target = rest[2:].strip().upper()
            if target.startswith("GAS"):
                raise DeviceRejectedError(
                    "模拟设备不支持远程改气体（与真实固件一致：气体需在仪表上选择）"
                )
            raise DeviceRejectedError(f"模拟设备不支持命令 {rest!r}")
        if upper.startswith("??D"):
            return f"{unit} pressure temperature volumetric_flow mass_flow setpoint gas"
        if upper.startswith("??M"):
            return f"{unit} Alicat Scientific, Inc. {self.cfg.label}"
        if upper == "T":
            return self._frame()
        raise DeviceRejectedError(f"模拟设备不支持命令 {rest!r}")


class SimulatorBus:
    """One virtual bus with multiple addressed devices."""

    def __init__(self, devices: list[DeviceConfig], latency_s: float = 0.012,
                 read_only: bool = False, anomaly_rate: float = 0.0):
        self.devices: dict[str, FakeDevice] = {}
        for cfg in devices:
            self.devices[cfg.id] = FakeDevice(
                cfg, latency_s=latency_s, anomaly_rate=anomaly_rate
            )
        units = [d.cfg.unit_id for d in self.devices.values()]
        if len(units) != len(set(units)):
            raise ValueError("模拟设备的 Unit ID 必须唯一")
        self.connected = False
        self.read_only = read_only
        self._lock = threading.RLock()

    def _check_write(self) -> None:
        if self.read_only:
            raise ReadOnlyViolation(
                "只读安全模式禁止修改流量或阀门状态。"
            )

    def connect(self) -> None:
        with self._lock:
            self.connected = True

    def disconnect(self) -> None:
        with self._lock:
            self.connected = False

    def poll_device(self, device: DeviceConfig) -> Frame:
        with self._lock:
            fake = self.devices[device.id]
            line = fake.command(build_poll(device.unit_id))
            return parse_frame(line, device.unit_id, device.setpoint_index)

    def set_setpoint(self, device: DeviceConfig, value: float) -> Frame:
        self._check_write()
        with self._lock:
            fake = self.devices[device.id]
            line = fake.command(build_setpoint(device.unit_id, value, device.decimals))
            return parse_frame(line, device.unit_id, device.setpoint_index)

    def shut_device(self, device: DeviceConfig) -> Frame:
        self._check_write()
        with self._lock:
            fake = self.devices[device.id]
            line = fake.command(build_shut(device.unit_id))
            return parse_frame(line, device.unit_id, device.setpoint_index)

    def hold_closed(self, device: DeviceConfig) -> Frame:
        self._check_write()
        with self._lock:
            fake = self.devices[device.id]
            line = fake.command(build_hold_closed(device.unit_id))
            return parse_frame(line, device.unit_id, device.setpoint_index)

    def cancel_hold(self, device: DeviceConfig) -> Frame:
        self._check_write()
        with self._lock:
            fake = self.devices[device.id]
            line = fake.command(build_cancel_hold(device.unit_id))
            return parse_frame(line, device.unit_id, device.setpoint_index)


    def set_units(self, device: DeviceConfig, unit: str) -> str:
        self._check_write()
        from .units import fps_target

        group, code = fps_target(unit)
        with self._lock:
            fake = self.devices[device.id]
            return fake.command(build_default_unit(device.unit_id, group, code))

    def detect_setpoint_dialect(self, device: DeviceConfig) -> str:
        """Mirror AlicatBus: a replied VE means a plain text setpoint."""
        try:
            info = self.read_info(device)
        except Exception:
            return "counts"
        return "text" if str(info.get("firmware") or "").strip() else "counts"

    def read_info(self, device: DeviceConfig) -> dict[str, str]:
        with self._lock:
            fake = self.devices[device.id]
            out: dict[str, str] = {}
            for key, command in (
                ("firmware", build_firmware(device.unit_id)),
                ("control", build_control_variable(device.unit_id)),
                ("setpoint", build_setpoint_query(device.unit_id)),
            ):
                try:
                    out[key] = fake.command(command)
                except Exception:
                    out[key] = ""
            return out

    def read_data_table(self, device: DeviceConfig) -> list[str]:
        """The ??D* capability table, in the shape the real bus returns."""
        with self._lock:
            fake = self.devices[device.id]
            unit = (device.unit or "SCCM").upper()
            full = f"{device.full_scale:g}"
            return [
                f"{device.unit_id} D00 NAME_______ TYPE____ MinVAL_ MaxVAL_ UNITS__",
                f"{device.unit_id} D01 Identifier char {device.unit_id} Z _",
                f"{device.unit_id} D02 Pressure signed +000.00 +160.00 PSIA",
                f"{device.unit_id} D03 Temperature signed -010.00 +050.00 C",
                f"{device.unit_id} D04 Volumetric signed +00.000 +{full} {unit}",
                f"{device.unit_id} D05 Mass signed +00.000 +{full} {unit}",
                f"{device.unit_id} D06 Setpoint signed +00.000 +{full} {unit}",
                f"{device.unit_id} D07 Gas char {fake.cfg.gas or 'Air'} Z _",
            ]

    def read_manufacturer(self, device: DeviceConfig) -> list[str]:
        with self._lock:
            fake = self.devices[device.id]
            return [f"{device.unit_id} M00 {fake.cfg.label or device.unit_id}",
                    f"{device.unit_id} M01 S/N DEMO-{device.unit_id}"]

    def scan(self) -> list[dict[str, str]]:
        found = []
        for fake in self.devices.values():
            if fake.online:
                found.append({
                    "unit_id": fake.cfg.unit_id,
                    "device_id": fake.cfg.id,
                    "label": fake.cfg.label,
                    "raw": fake._frame(),
                })
        return found
