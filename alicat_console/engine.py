"""High-level control engine: preflight, apply, verify, shut down safely."""
from __future__ import annotations

import logging
import math
import time
from dataclasses import replace
from datetime import datetime
from typing import Any, Callable

from .models import (
    ApplyEntry, ApplyResult, AppConfig, Condition, ConnectionResult,
    DeviceConfig, DeviceSnapshot, Frame, ShutResult,
)
from .protocol import (
    supports_fps,
    build_setpoint, build_tare,
    DeviceRejectedError, gas_matches, infer_setpoint_decimals,
    parse_data_table, parse_manufacturer,
    parse_control_variable, parse_setpoint_query, round_to_decimals,
    setpoint_tolerance,
)
from .errors import TransportError
from .protocol import FrameNoiseError
from .units import same_unit

logger = logging.getLogger(__name__)

PRESSURE_CONTROL = {"abs_pressure", "gauge_pressure", "diff_pressure",
                    "second_abs_pressure", "second_gauge_pressure",
                    "second_diff_pressure"}

LogCallback = Callable[[str, str], None]


class Engine:
    def __init__(self, cfg: AppConfig, bus: Any, log_cb: LogCallback | None = None,
                 read_only: bool = False):
        self.cfg = cfg
        self.bus = bus
        self.log_cb = log_cb
        self.read_only = read_only
        self.connected = False
        self.snapshots: dict[str, DeviceSnapshot] = {
            d.id: DeviceSnapshot(device_id=d.id, unit_id=d.unit_id)
            for d in cfg.devices
        }
        self.safe_latch = False
        self.last_condition: Condition | None = None
        self.last_apply: ApplyResult | None = None
        self.connection_warnings: list[str] = []
        self._retry_state: dict[str, dict[str, float]] = {}
        self._noise_counts: dict[str, int] = {}
        self._eeprom_writes: dict[str, int] = {}
        self.dialect_notes: dict[str, str] = {}
        # Last successful tare per device; protects the EEPROM from a loop.
        self._tare_at: dict[str, float] = {}
        # Absolute pressure seen right after connecting, while the rig is still
        # vented.  Gauge readings are measured against the mean of a short
        # window: one sample carries the sensor noise straight into every
        # gauge value that follows.
        self._zero_pressure: dict[str, float] = {}
        self._zero_window: dict[str, list[float]] = {}
        self._zero_started: dict[str, float] = {}
        self._zero_last: dict[str, float] = {}
        self._device_by_id = {d.id: d for d in cfg.devices}

    # ------------------------------------------------------------------
    # logging helpers
    # ------------------------------------------------------------------
    def _log(self, level: str, message: str) -> None:
        logger.log(getattr(logging, level.upper(), logging.INFO), message)
        if self.log_cb:
            try:
                self.log_cb(level.upper(), message)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # connection and polling
    # ------------------------------------------------------------------
    def connect(self) -> ConnectionResult:
        warnings: list[str] = []
        try:
            self.bus.connect()
            self.connected = True
        except Exception as exc:
            self.connected = False
            return ConnectionResult(False, f"连接失败：{exc}", [], [str(exc)])

        self._retry_state.clear()
        port_errors = dict(getattr(self.bus, "port_errors", {}) or {})
        holder_hint = ""
        if any("拒绝访问" in str(text) or "access is denied" in str(text).lower()
               for text in port_errors.values()):
            # The usual cause on this rig is another program holding the port.
            from .portinfo import running_apps

            holders = running_apps()
            if holders:
                holder_hint = "；可能占用的程序：" + "、".join(holders)
        for port_id, err in port_errors.items():
            # The hint belongs inside the appended string: the old form added
            # it to append()'s return value, so a failing port raised
            # TypeError instead of reporting which port failed.
            warnings.append(f"串口 {port_id}: {err}{holder_hint}")
        for device in self.cfg.devices:
            if not device.enabled:
                continue
            snap = self._poll_one(device, initial=True, warnings=warnings)
            if snap.online:
                self._read_info(device, warnings)
                self._apply_auto_dialect(device)
            else:
                self._schedule_retry(device)

        online = sum(1 for d in self.cfg.devices if d.enabled and self.snapshots[d.id].online)
        total = sum(1 for d in self.cfg.devices if d.enabled)
        if online == 0:
            # DeviceConfig carries a port id, not a port name; asking for
            # .port raised AttributeError exactly when every device was down,
            # hiding the real connection error behind a traceback.
            required_ports = {
                d.port_id for d in self.cfg.devices if d.enabled and d.port_id
            }
            if required_ports and required_ports.issubset(port_errors):
                msg = "串口打开失败：" + "；".join(
                    f"{port}: {port_errors[port]}"
                    for port in sorted(required_ports)
                )
                self._log("ERROR", msg)
                self.connected = False
                try:
                    self.bus.disconnect()
                except Exception:
                    pass
                return ConnectionResult(False, msg, [], warnings)
            msg = "串口已打开，但没有任何受控设备响应。请检查 Unit ID、波特率、供电和接线。"
        elif online < total:
            msg = f"已连接 {online}/{total} 台设备；请先处理离线设备。"
        else:
            msg = f"已连接 {online}/{total} 台设备。"
        self.connection_warnings = warnings
        self._log("INFO", msg)
        return ConnectionResult(True, msg, self.snapshot_list(), warnings)

    def disconnect(self) -> None:
        try:
            self.bus.disconnect()
        finally:
            self.connected = False

    def _read_info(self, device: DeviceConfig, warnings: list[str]) -> None:
        try:
            info = self.bus.read_info(device)
        except Exception as exc:
            warnings.append(f"{device.id}: 读取设备信息失败：{exc}")
            return
        snap = self.snapshots[device.id]
        supported = info.get("supported") or {}
        firmware = (info.get("firmware") or "").strip()
        if firmware:
            snap.firmware = firmware
        # A firmware that answers only the poll and ??D* is not a fault: say so
        # once, at INFO, instead of reporting three parse failures as warnings.
        if supported and not all(supported.get(k, True)
                                  for k in ("firmware", "control", "setpoint")):
            missing = [label for key, label in (
                ("firmware", "VE"), ("control", "LV"), ("setpoint", "LS"))
                if not supported.get(key, True)]
            self._log(
                "INFO",
                f"{device.label}（Unit {device.unit_id}）：该固件不响应 "
                f"{'/'.join(missing)}，已跳过设备身份读取；"
                "单位与控制变量以配置和轮询为准。",
            )
        control_raw = (info.get("control") or "").strip()
        if control_raw:
            try:
                code, description = parse_control_variable(control_raw)
                snap.control_variable = description
                if description in PRESSURE_CONTROL:
                    warnings.append(
                        f"{device.id}: 当前控制变量是 {description}，不是流量；"
                        "应用流量设定前必须改为流量控制。"
                    )
                elif description == "unknown":
                    warnings.append(f"{device.id}: 控制变量未知（LV={code}）。")
            except Exception:
                if supported.get("control", True):
                    warnings.append(f"{device.id}: 无法解析 LV 响应。")
        setpoint_raw = (info.get("setpoint") or "").strip()
        if setpoint_raw:
            try:
                parsed = parse_setpoint_query(setpoint_raw)
                label = (parsed.get("unit_label") or "").strip()
                if label:
                    snap.unit_label = label
                    if device.unit and label.upper() != device.unit.upper():
                        warnings.append(
                            f"{device.id}: 设备单位显示 {label}，配置为 {device.unit}；"
                            "首次应用前必须核对。"
                        )
            except Exception:
                pass
        # No LS answer means the unit is still unknown.  The ??D* table carries
        # the same information and every firmware generation answers it, so use
        # it as the fallback instead of leaving the card on the configured unit
        # by accident.
        # Read the capability table for every device, not only the ones that
        # cannot answer LS: it carries the engineering unit of each quantity,
        # which the settings dashboard shows and the documentation needs.
        if True:
            try:
                rows = self.bus.read_data_table(device)
                snap.table_rows = list(rows)[:40]
                table = parse_data_table(rows)
                # GP07 puts the nameplate inside ??D*; 10v23 answers ??M*.
                identity = parse_manufacturer(rows)
                if not identity.get("model") or not identity.get("serial"):
                    try:
                        identity.update(parse_manufacturer(
                            self.bus.read_manufacturer(device)))
                    except Exception:
                        pass
                if identity.get("model"):
                    snap.model = identity["model"]
                if identity.get("serial"):
                    snap.serial = identity["serial"]
                snap.data_table = table
                unit = (table.get("mass flow") or table.get("mass") or {}).get(
                    "unit", "")
                if unit and unit != "_" and not snap.unit_label:
                    snap.unit_label = unit
                    if device.unit and unit.upper() != device.unit.upper():
                        warnings.append(
                            f"{device.id}: 设备数据表单位是 {unit}，配置为 "
                            f"{device.unit}；请核对。"
                        )
            except Exception as exc:
                warnings.append(f"{device.id}: 读取设备数据表失败：{exc}")


    NOISE_RETRIES = 2
    NOISE_BEFORE_OFFLINE = 3

    def _noise_streak(self, device_id: str) -> int:
        return self._noise_counts.get(device_id, 0)

    def _note_noise(self, device: DeviceConfig, exc: Exception,
                    old: DeviceSnapshot) -> DeviceSnapshot:
        """Keep the device online through a damaged frame.

        Treating one flipped byte as a dropout is what makes a console look
        like it "randomly lost a healthy device": the operator sees a grey
        card and has no idea why.  A damaged frame keeps the last good values,
        shows a transient note and is retried immediately.
        """
        count = self._noise_counts.get(device.id, 0) + 1
        self._noise_counts[device.id] = count
        if count >= self.NOISE_BEFORE_OFFLINE:
            raise exc  # the caller turns this into a real dropout
        note = f"响应噪声（{count}/{self.NOISE_BEFORE_OFFLINE}）：{exc}"
        snap = replace(old, error=note, online=bool(old.online),
                       retry_count=old.retry_count)
        self.snapshots[device.id] = snap
        return snap

    def _poll_one(self, device: DeviceConfig, initial: bool = False,
                  warnings: list[str] | None = None) -> DeviceSnapshot:
        old = self.snapshots.get(device.id) or DeviceSnapshot(device.id, device.unit_id)
        t0 = time.monotonic()
        try:
            frame = self.bus.poll_device(device)
            latency = (time.monotonic() - t0) * 1000.0
            was_offline = not old.online
            recovering = was_offline and (old.error or old.retry_count)
            if recovering:
                # Reconnecting IS connecting: the operator's rule is a fresh
                # continuous average every time the link is established, and
                # this happens before the frame is turned into a snapshot so
                # the very first sample already belongs to the new window.
                self._reset_zero(device.id)
            snap = self._snap_from_frame(device, frame, latency)
            self.snapshots[device.id] = snap
            self._noise_counts.pop(device.id, None)
            self._retry_state.pop(device.id, None)
            if recovering:
                self._log(
                    "INFO",
                    f"{device.label}（Unit {device.unit_id} / {device.port_id}）通讯恢复。",
                )
            if was_offline and self.safe_latch and snap.online and not self.read_only:
                self._log("WARN", f"{device.id}: 重连后处于安全锁，补发 0 设定值。")
                try:
                    self.bus.shut_device(device)
                    frame2 = self.bus.poll_device(device)
                    snap = self._snap_from_frame(device, frame2, latency)
                    self.snapshots[device.id] = snap
                except Exception as exc:
                    snap.error = f"安全补 0 失败：{exc}"
                    snap.online = False
            return snap
        except FrameNoiseError as exc:
            # One damaged frame: keep the reading, try again right away.
            for _attempt in range(self.NOISE_RETRIES):
                try:
                    frame = self.bus.poll_device(device)
                except FrameNoiseError as again:
                    exc = again
                    continue
                except Exception:
                    break
                snap = self._snap_from_frame(
                    device, frame, (time.monotonic() - t0) * 1000.0)
                self.snapshots[device.id] = snap
                self._noise_counts.pop(device.id, None)
                self._retry_state.pop(device.id, None)
                return snap
            return self._note_noise(device, exc, old)
        except Exception as exc:
            latency = (time.monotonic() - t0) * 1000.0
            # Carry what the device already told us: the nameplate, the
            # table, the totalizer and the zero survive a dropout, so the
            # card keeps showing them instead of falling back to dashes.
            snap = DeviceSnapshot(
                device_id=device.id, unit_id=device.unit_id, online=False,
                error=str(exc), latency_ms=latency,
                firmware=old.firmware, control_variable=old.control_variable,
                unit_label=old.unit_label, decimals=old.decimals,
                retry_count=old.retry_count, next_retry_s=old.next_retry_s,
                model=old.model, serial=old.serial,
                data_table=old.data_table, table_rows=old.table_rows,
                total=old.total, gauge_zero=old.gauge_zero,
            )
            self.snapshots[device.id] = snap
            if warnings is not None:
                warnings.append(f"{device.id}: {exc}")
            # Do not log every poll: the retry scheduler emits a throttled
            # diagnosis (first attempt / every fifth) with Unit and port.
            return snap

    EEPROM_BUDGET = 2

    def _note_eeprom_write(self, device: DeviceConfig, what: str) -> None:
        count = self._eeprom_writes.get(device.id, 0) + 1
        self._eeprom_writes[device.id] = count
        if count > self.EEPROM_BUDGET:
            raise RuntimeError(
                f"{device.unit_id}: 本次会话已写 EEPROM {count - 1} 次，"
                f"达到上限 {self.EEPROM_BUDGET}；{what} 被拒绝")
        self._log("WARN", f"{device.unit_id}: EEPROM 写入 {what}"
                           f"（{count}/{self.EEPROM_BUDGET}）")

    def _apply_auto_dialect(self, device: DeviceConfig) -> None:
        """Replace a hard-coded dialect with a measured one."""
        mode = (getattr(device, "setpoint_mode", "") or "auto").lower()
        if mode not in ("auto", ""):
            return
        try:
            detected = self.bus.detect_setpoint_dialect(device)
        except Exception as exc:
            self._log("WARN", f"{device.unit_id}: 方言探测失败：{exc}")
            return
        device.setpoint_mode = detected
        self.dialect_notes[device.id] = detected
        self._log("INFO", f"{device.unit_id}: 设定值方言自动识别为 "
                           f"{'明文' if detected == 'text' else '刻度'}")

    def _snap_from_frame(self, device: DeviceConfig, frame: Frame,
                         latency_ms: float) -> DeviceSnapshot:
        old = self.snapshots.get(device.id)
        return DeviceSnapshot(
            device_id=device.id,
            unit_id=frame.unit_id,
            online=True,
            setpoint=frame.setpoint,
            mass_flow=frame.mass_flow,
            volumetric_flow=frame.volumetric_flow,
            pressure=frame.pressure,
            temperature=frame.temperature,
            gas=frame.gas,
            status=list(frame.status),
            raw=frame.raw,
            latency_ms=latency_ms,
            firmware=old.firmware if old else "",
            control_variable=old.control_variable if old else "",
            unit_label=old.unit_label if old else "",
            decimals=infer_setpoint_decimals(
                frame.raw, device.setpoint_index
            ) if frame.raw else (old.decimals if old else device.decimals),
            total=frame.total,
            gauge_zero=self._capture_zero(device.id, frame.pressure),
            data_table=dict(old.data_table) if old else {},
            model=old.model if old else "",
            serial=old.serial if old else "",
        )

    def _reset_zero(self, device_id: str) -> None:
        self._zero_pressure.pop(device_id, None)
        self._zero_window.pop(device_id, None)
        self._zero_started.pop(device_id, None)
        self._zero_last.pop(device_id, None)

    ZERO_WINDOW_S = 8.0
    # A gap longer than this breaks "continuous": the window restarts instead
    # of freezing on the first sample after a reconnect.
    ZERO_GAP_S = 2.0


    def _capture_zero(self, device_id: str,
                      pressure: float | None) -> float | None:
        """Average the vented pressure over the first seconds after connect.

        Whatever the rig sits at when the console starts is the reference: on a
        bench that is room air, in a pressure chamber it is the chamber.  The
        reading is taken as measured - no range check, no adjustment.  Eight
        seconds of samples (roughly 40 readings) keep the sensor noise out of
        every value that follows; a single sample would bake one random
        instant into the whole session.  Until the window
        closes the running mean is used, so the card does not show a blank.
        """
        import time

        if device_id in self._zero_pressure:
            return self._zero_pressure[device_id]
        if pressure is None:
            return None
        now = time.monotonic()
        window = self._zero_window.setdefault(device_id, [])
        last = self._zero_last.get(device_id)
        if last is not None and now - last > self.ZERO_GAP_S:
            window.clear()
        if not window:
            self._zero_started[device_id] = now
        window.append(float(pressure))
        self._zero_last[device_id] = now
        mean = sum(window) / len(window)
        started = self._zero_started.get(device_id, now)
        # Two samples minimum: a zero-length window must not freeze on the
        # very first reading.
        if len(window) >= 2 and (now - started >= self.ZERO_WINDOW_S
                                 or len(window) >= 60):
            self._zero_pressure[device_id] = mean
            spread = max(window) - min(window)
            elapsed = now - started
            self._log(
                "INFO",
                f"{device_id}: 表压零点取设备连接后 {elapsed:.1f} s 内 "
                f"{len(window)} 次读数的平均 {mean:.3f} PSIA"
                f"（{mean * 6.894757:.1f} kPa，极差 {spread:.3f} PSI），"
                f"后续表压相对它计算。",
            )
            return mean
        return mean

    def _schedule_retry(self, device: DeviceConfig) -> None:
        state = self._retry_state.get(device.id, {"attempts": 0.0, "next": 0.0})
        attempts = int(state.get("attempts", 0)) + 1
        delay = min(5.0, 0.5 * (2 ** min(attempts - 1, 4)))
        state["attempts"] = attempts
        state["next"] = time.monotonic() + delay
        self._retry_state[device.id] = state
        snap = self.snapshots.get(device.id)
        if snap:
            snap.retry_count = attempts
            snap.next_retry_s = delay
        if attempts == 1 or attempts % 5 == 0:
            self._log(
                "WARN",
                f"{device.label}（Unit {device.unit_id} / 串口 {device.port_id}）"
                f"自动重试第 {attempts} 次，{delay:.1f}s 后重新轮询；"
                f"最近错误：{getattr(snap, 'error', '') or '无响应'}",
            )

    def set_read_only(self, flag: bool) -> None:
        self.read_only = bool(flag)
        try:
            self.bus.set_read_only(bool(flag))
        except Exception:
            pass

    def poll_all(self) -> list[DeviceSnapshot]:
        if not self.connected:
            return self.snapshot_list()
        now = time.monotonic()
        for device in self.cfg.devices:
            if not device.enabled:
                continue
            snap = self.snapshots.get(device.id)
            state = self._retry_state.get(device.id)
            if snap and not snap.online and state and now < state.get("next", 0):
                snap.next_retry_s = max(0.0, state["next"] - now)
                continue
            new_snap = self._poll_one(device)
            if new_snap.online:
                self._retry_state.pop(device.id, None)
            else:
                self._schedule_retry(device)
        return self.snapshot_list()

    def reconnect(self) -> ConnectionResult:
        safe = self.safe_latch
        try:
            self.bus.disconnect()
        except Exception:
            pass
        self.connected = False
        if safe:
            for snap in self.snapshots.values():
                snap.online = False
        result = self.connect()
        self.safe_latch = safe
        return result

    def snapshot_list(self) -> list[DeviceSnapshot]:
        return [self.snapshots[d.id] for d in self.cfg.devices if d.enabled]

    # ------------------------------------------------------------------
    # preflight
    # ------------------------------------------------------------------
    def preflight(self, condition: Condition) -> tuple[list[str], list[str]]:
        errors: list[str] = []
        warnings: list[str] = []
        if not self.connected:
            errors.append("尚未连接设备。")
        if self.safe_latch:
            warnings.append("当前处于安全归零锁；成功应用新工况后会解除。")
        errors.extend(condition.errors)
        warnings.extend(condition.warnings)
        if not condition.targets:
            errors.append(
                "没有已关联的设备来源列，未执行任何写入；"
                "请先在设备卡片选择来源列。"
            )

        for device in self.cfg.devices:
            if not device.enabled:
                continue
            snap = self.snapshots.get(device.id)
            target = condition.targets.get(device.id)
            if target is None:
                # Device has no associated source column in this workbook;
                # it is intentionally not part of this condition.
                continue
            if not math.isfinite(target):
                errors.append(f"{device.id}: 目标值不是有限数字。")
                continue
            target = round_to_decimals(target, device.decimals)
            if device.full_scale <= 0:
                errors.append(f"{device.id}: 满量程未确认，禁止应用；请先在设备设置中填写。")
                continue
            if device.max_setpoint <= 0:
                errors.append(f"{device.id}: 最大设定值未确认，禁止应用。")
                continue
            limit = min(device.full_scale, device.max_setpoint)
            if target < 0:
                errors.append(f"{device.id}: 目标 {target} < 0。")
            if limit > 0 and abs(target) > limit + 1e-9:
                errors.append(
                    f"{device.id}: 目标 {target} 超出允许上限 {limit} {device.unit}。"
                )
            if not snap or not snap.online:
                # Offline is the first-order blocker for this device; report it
                # before the range/gas/unit checks it also invalidates.
                errors.insert(0, f"{device.id}: 离线，不能应用。")
                continue
            if snap.status:
                critical = [s for s in snap.status if s in ("ADC", "OPL")]
                if critical:
                    errors.append(f"{device.id}: 设备状态 {','.join(critical)}，禁止应用。")
            if device.gas_check:
                if not snap.gas:
                    errors.append(f"{device.id}: 无法从数据帧确认气体。")
                elif not gas_matches(device.gas, snap.gas):
                    errors.append(
                        f"{device.id}: 设备回读气体 {snap.gas}，与期望 "
                        f"{device.gas} 不一致（列声明或设备设置）。"
                    )
            if snap.control_variable in PRESSURE_CONTROL:
                errors.append(
                    f"{device.id}: 控制变量是 {snap.control_variable}，不是流量。"
                )
            elif not snap.control_variable and device.strict_control_check:
                errors.append(f"{device.id}: 无法确认控制变量是流量。")
            elif not snap.control_variable:
                warnings.append(f"{device.id}: 未能读取控制变量，请人工确认是流量控制。")
            if device.unit and not snap.unit_label and device.strict_control_check:
                # An unreadable unit is not a pass: applying would write the
                # configured number into a device whose scale is unknown.
                errors.append(
                    f"{device.id}: 未能读取设备单位，无法确认 {device.unit} 的写入刻度。"
                )
            elif (snap.unit_label and device.unit
                    and not same_unit(snap.unit_label, device.unit)):
                errors.append(
                    f"{device.id}: 设备单位 {snap.unit_label} 与配置 {device.unit} 不一致。"
                )
        return (
            [self._humanize(message) for message in errors],
            [self._humanize(message) for message in warnings],
        )

    def _device_name(self, device) -> str:
        snap = self.snapshots.get(device.id)
        gas = snap.gas if snap and snap.gas else ""
        if device.unit_id:
            return f"Unit {device.unit_id}" + (f" · {gas}" if gas else "")
        return device.label or device.id

    def _humanize(self, message: str) -> str:
        for device in self.cfg.devices:
            name = self._device_name(device)
            message = message.replace(f"{device.id}:", f"{name}:")
            message = message.replace(f"{device.id} ", f"{name} ")
        return message

    # ------------------------------------------------------------------
    # apply / shut
    # ------------------------------------------------------------------
    def apply_condition(self, condition: Condition) -> ApplyResult:
        started = time.monotonic()
        ts = datetime.now().isoformat(timespec="seconds")
        if self.read_only:
            msg = "只读安全模式：禁止修改流量或阀门状态。"
            self._log("WARN", msg)
            return ApplyResult(False, msg, condition=condition, timestamp=ts)
        errors, warnings = self.preflight(condition)
        if errors:
            msg = "预检失败：" + "；".join(errors[:6])
            self._log("ERROR", msg)
            return ApplyResult(False, msg, condition=condition, timestamp=ts)
        writable = [
            d for d in self.cfg.devices
            if d.enabled and d.id in condition.targets
        ]
        if not writable:
            msg = "没有已启用且已关联的目标设备，未执行任何写入。"
            self._log("ERROR", msg)
            return ApplyResult(False, msg, condition=condition, timestamp=ts)

        # If a previous Shut used HC, cancel the hold before applying.
        for device in self.cfg.devices:
            if not device.enabled or device.id not in condition.targets:
                continue
            snap = self.snapshots.get(device.id)
            if snap and ("HLD" in snap.status):
                try:
                    self.bus.cancel_hold(device)
                    self._log("INFO", f"{device.id}: 已取消阀门保持。")
                except Exception as exc:
                    msg = f"{device.id}: 取消阀门保持失败：{exc}"
                    self._log("ERROR", msg)
                    shut = self.shut_all()
                    return ApplyResult(
                        False, msg, condition=condition,
                        duration_ms=(time.monotonic() - started) * 1000.0,
                        fail_safe_message=shut.message, timestamp=ts,
                    )

        entries: list[ApplyEntry] = []
        t_first: float | None = None
        t_last: float | None = None
        apply_error = ""
        start_actual = {
            d.id: (self.snapshots.get(d.id).mass_flow
                   if self.snapshots.get(d.id) else None)
            for d in self.cfg.devices if d.enabled
        }

        targets = [
            (d, round_to_decimals(float(condition.targets[d.id]), d.decimals))
            for d in self.cfg.devices
            if d.enabled and d.id in condition.targets
        ]
        rounded = [
            f"{d.id} {float(condition.targets[d.id]):g}→{target:g}"
            for d, target in targets
            if abs(float(condition.targets[d.id]) - target) > 1e-12
        ]
        if rounded:
            self._log("INFO", "按设备精度四舍五入：" + "；".join(rounded))

        # Optional synchronized linear ramp. Default 0 means one write per
        # device, which is the normal operating mode.
        ramp_s = max(0.0, float(self.cfg.safety.ramp_seconds or 0.0))
        if ramp_s > 0:
            start_values: dict[str, float] = {}
            for d, target in targets:
                snap = self.snapshots.get(d.id)
                start_values[d.id] = float(snap.setpoint) if snap and snap.setpoint is not None else 0.0
            steps = max(1, int(ramp_s / 0.1))
            for step in range(1, steps + 1):
                for d, target in targets:
                    value = start_values[d.id] + (target - start_values[d.id]) * step / steps
                    try:
                        frame = self.bus.set_setpoint(d, value)
                    except Exception as exc:
                        apply_error = f"{d.id}: 斜坡写入失败：{exc}"
                        break
                    if step == steps:
                        t_last = time.monotonic()
                    if t_first is None:
                        t_first = time.monotonic()
                if apply_error:
                    break
                time.sleep(0.1)

        if not apply_error:
            for d, target in targets:
                try:
                    frame = self.bus.set_setpoint(d, target)
                    if t_first is None:
                        t_first = time.monotonic()
                    t_last = time.monotonic()
                    entry = self._entry(d, target, frame, start_actual.get(d.id))
                    # Verify the setpoint field, retrying once.
                    tolerance = setpoint_tolerance(d, self.cfg.safety.verify_tolerance)
                    if entry.readback is None or abs(entry.readback - target) > tolerance:
                        frame2 = self.bus.set_setpoint(d, target)
                        entry = self._entry(d, target, frame2, start_actual.get(d.id))
                    if entry.readback is None or abs(entry.readback - target) > tolerance:
                        raise TransportError(
                            f"回读 setpoint={entry.readback}，目标={target}，"
                            f"超出容差 {tolerance}"
                        )
                    if entry.status and any(s in ("ADC", "OPL") for s in entry.status):
                        raise TransportError(f"设备状态异常：{','.join(entry.status)}")
                    entries.append(entry)
                except Exception as exc:
                    apply_error = f"{d.id}: {exc}"
                    entries.append(ApplyEntry(
                        device_id=d.id, label=d.label, target=target,
                        readback=None, actual=None, unit=d.unit,
                        unit_id=d.unit_id, actual_start=start_actual.get(d.id),
                        error=str(exc),
                    ))
                    break

        duration = (time.monotonic() - started) * 1000.0
        skew = ((t_last - t_first) * 1000.0) if t_first and t_last else None

        if apply_error:
            self._log("ERROR", "应用失败：" + apply_error)
            fail_msg = ""
            if self.cfg.safety.on_failure == "shut_all":
                shut = self.shut_all()
                fail_msg = shut.message
            self.safe_latch = True
            msg = "应用失败：" + apply_error
            if fail_msg:
                msg += "；" + fail_msg
            return ApplyResult(
                False, msg, condition=condition, entries=entries,
                duration_ms=duration, skew_ms=skew,
                fail_safe_message=fail_msg, timestamp=ts,
            )

        # Let the valves settle briefly, then refresh actual readings.
        time.sleep(0.15)
        by_id = {e.device_id: e for e in entries}
        for device in self.cfg.devices:
            if not device.enabled:
                continue
            snap = self._poll_one(device)
            entry = by_id.get(device.id)
            if entry:
                entry.actual = snap.mass_flow
                entry.status = list(snap.status)
        duration = (time.monotonic() - started) * 1000.0
        if not entries:
            msg = "应用未产生任何设备写入，已按失败处理。"
            self._log("ERROR", msg)
            self.safe_latch = True
            return ApplyResult(
                False, msg, condition=condition, entries=entries,
                duration_ms=duration, timestamp=ts,
            )
        self.safe_latch = False
        self.last_condition = condition
        self.last_apply = ApplyResult(
            True, "已应用 " + condition.display_name, condition=condition,
            entries=entries, duration_ms=duration, skew_ms=skew, timestamp=ts,
        )
        if warnings:
            self._log("WARN", "；".join(warnings[:4]))
        success_msg = (
            f"应用成功：{condition.display_name}，耗时 {duration:.0f} ms"
        )
        if skew is not None:
            success_msg += f"，首尾差 {skew:.0f} ms"
        self._log("INFO", success_msg)
        return self.last_apply

    def _entry(self, device: DeviceConfig, target: float, frame: Frame,
               actual_start: float | None = None) -> ApplyEntry:
        decimals = int(getattr(device, "decimals", 4) or 4)
        return ApplyEntry(
            device_id=device.id, label=device.label, target=target,
            readback=frame.setpoint, actual=frame.mass_flow, unit=device.unit,
            unit_id=device.unit_id, actual_start=actual_start,
            status=list(frame.status),
            command=build_setpoint(device.unit_id, target, decimals),
            frame=getattr(frame, "raw", "") or "",
        )

    def change_gas(self, device_id: str, gas: str) -> tuple[bool, str]:
        """Write the calibrated gas and only then update the configuration.

        Refused while any meter is commanded, exactly like a source rebinding:
        changing the gas changes what the numbers mean, so it waits for zero.
        """
        if self.read_only:
            return False, "只读安全模式：禁止修改气体。"
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None or not device.enabled:
            return False, f"{device_id}: 设备未启用"
        if not self.connected:
            return False, "尚未连接设备。"
        for other in self.cfg.devices:
            if not other.enabled:
                continue
            snap = self.snapshots.get(other.id)
            setpoint = getattr(snap, "setpoint", None) if snap else None
            if setpoint is not None and abs(float(setpoint)) > 1e-9:
                msg = (f"{other.label}: 设定 {setpoint:g} {other.unit} 非零，"
                       "禁止修改气体；请先全部归零。")
                self._log("WARN", msg)
                return False, msg
        try:
            self._note_eeprom_write(device, "改气体")
            self.bus.set_gas(device, gas)
        except Exception as exc:  # noqa: BLE001 - reported to the operator
            msg = f"{device.label}: 气体写入失败：{exc}"
            self._log("ERROR", msg)
            return False, msg
        device.gas = gas
        msg = f"{device.label}: 气体已写入设备并回读确认 → {gas}"
        self._log("INFO", msg)
        return True, msg

    def change_units(self, device_id: str, unit: str) -> tuple[bool, str]:
        """Actually switch the instrument units and verify by readback.

        The whole point of associating a column that declares SLPM is to
        make the instrument report SLPM; refusing because the readback still
        says SCCM would be circular.  So this sends the GP unit command and
        then re-reads LS: only the readback decides success.
        """
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return False, f"{device_id}: 没有这台设备"
        target = (unit or "").strip().upper()
        if not target:
            return False, f"{device.label or device_id}: 目标单位为空"
        if self.read_only:
            return False, f"{device.label}: 只读安全模式，未修改设备单位。"
        if not self.connected:
            return False, f"{device.label}: 尚未连接，未修改设备单位。"
        try:
            info = self.bus.read_info(device)
            firmware = str(info.get("firmware") or "")
        except Exception:
            firmware = ""
        if not supports_fps(firmware):
            return False, (f"{device.label}: 固件 {firmware or '未知'} 不支持 FPS 单位写入"
                         "（6v+ 才有）；已改由软件换算显示单位")
        try:
            self._note_eeprom_write(device, "改单位")
            self.bus.set_units(device, target)
        except Exception as exc:
            self._log("ERROR", f"{device.label}: 单位切换到 {target} 被拒绝：{exc}")
            return False, f"{device.label}: 单位切换到 {target} 被拒绝：{exc}"
        readback = ""
        try:
            info = self.bus.read_info(device)
            readback = (parse_setpoint_query(info.get("setpoint") or "")
                        .get("unit_label") or "").strip()
            if not readback:
                # GP07 firmware never answers LS, so confirm the switch from
                # the ??D* table instead of reporting a failure that is not one.
                rows = self.bus.read_data_table(device)
                table = parse_data_table(rows)
                readback = (table.get("mass flow") or table.get("mass") or {})
                readback = (readback.get("unit") or "").strip()
                if readback:
                    snap_table = self.snapshots.get(device.id)
                    if snap_table is not None:
                        snap_table.data_table = table
                        snap_table.unit_label = readback
                    self._log(
                        "INFO",
                        f"{device.label}: 以设备数据表单位 {readback} 作为回读确认"
                        "（该固件不响应 LS）。",
                    )
        except Exception as exc:
            self._log("WARN", f"{device.label}: 切换后无法回读单位：{exc}")
        snap = self.snapshots.get(device.id)
        if readback:
            if snap is not None:
                snap.unit_label = readback
            if same_unit(readback, target):
                self._log(
                    "INFO",
                    f"{device.label}: 设备单位已切换为 {readback}（已回读确认）。",
                )
                return True, f"设备单位已切换为 {readback}"
            self._log(
                "ERROR",
                f"{device.label}: 已发送单位切换，但设备回读仍是 {readback}，未生效。",
            )
            return False, f"设备回读仍是 {readback}，切换未生效"
        self._log("WARN", f"{device.label}: 已发送单位切换，但设备未回读单位，无法确认。")
        return False, "设备未回读单位，无法确认"

    # -- zero / tare -----------------------------------------------------

    def tare_device(self, device_id: str, confirm_zero_flow: bool = False,
                    min_interval_s: float = 600.0) -> tuple[bool, str]:
        """Re-zero one flow sensor (device command $$V; $$P is pressure).

        Taring writes EEPROM: Alicat documents that repeated tares in quick
        succession can wear it out, and that a tare taken while the device is
        controlling or flowing records a wrong zero.  Both conditions are
        enforced here rather than in the UI, so no other caller can skip them.

        Nothing is sent unless every guard passes.
        """
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return False, f"{device_id}: no such device"
        if self.read_only:
            return False, f"{device.label}: 只读安全模式，未执行零点校验。"
        if not self.connected:
            return False, f"{device.label}: 尚未连接，无法零点校验。"

        snap = self.snapshots.get(device.id)
        if snap is None or not snap.online:
            return False, f"{device.label}: 设备离线，无法零点校验。"

        last = self._tare_at.get(device.id)
        if last is not None and (time.monotonic() - last) < min_interval_s:
            wait_s = int(min_interval_s - (time.monotonic() - last))
            return False, (f"{device.label}: 距上次调零不足 {int(min_interval_s)} 秒，"
                           f"请等待 {wait_s} 秒（保护 EEPROM）。")

        # Guard 1: not controlling.  A non-zero setpoint means the loop is
        # driving the valve, and a tare would bake in a wrong zero.
        zero_tol = max(1e-9, 0.001 * max(device.full_scale, 0.0))
        if snap.setpoint is not None and abs(snap.setpoint) > zero_tol:
            return False, (f"{device.label}: 设定值为 {snap.setpoint:g}，未归零；"
                           "调零前必须先把设定值归零并停止控制。")

        # Guard 2: no flow.  A tare on a flowing sensor records flow as zero.
        flow_floor = max(1e-9, 0.01 * max(device.full_scale, 0.0))
        flows = [v for v in (snap.mass_flow, snap.volumetric_flow) if v is not None]
        if flows and max(abs(v) for v in flows) > flow_floor:
            return False, (f"{device.label}: 流量读数 {max(abs(v) for v in flows):g}，"
                           "不为零；调零前必须关断气源。")
        if not confirm_zero_flow:
            return False, f"{device.label}: 未确认零流量，已取消。"

        before = (snap.mass_flow, snap.pressure, snap.temperature)
        self._note_eeprom_write(device, "调零")
        try:
            answer = self.bus.tare_device(device)
        except Exception as exc:
            self._log("ERROR", f"{device.label}: 调零被拒绝：{exc}")
            return False, f"{device.label}: 调零被拒绝：{exc}"
        pressure_note = ""
        try:
            pressure_answer = self.bus.tare_pressure(device)
            pressure_note = f"；压力调零应答 {pressure_answer!r}"
        except Exception as exc:  # noqa: BLE001 - flow tare already succeeded
            pressure_note = f"；压力调零失败 {exc}"
        self._tare_at[device.id] = time.monotonic()
        self._log("INFO",
                  f"{device.label}: 已发送调零命令 {build_tare(device.unit_id)}，"
                  f"设备应答 {answer!r}{pressure_note}")

        after_snap = self._poll_one(device)
        if not after_snap.online:
            return True, (f"{device.label}: 调零命令已发送，但回读失败"
                          f"（{after_snap.error}）。")
        self._log("INFO",
                  f"{device.label}: 调零后流量 {after_snap.mass_flow!r}"
                  f"（调零前 {before[0]!r}），压力 {after_snap.pressure!r}，"
                  f"温度 {after_snap.temperature!r}。")
        return True, (f"{device.label}: 调零完成，调零后流量 "
                      f"{after_snap.mass_flow!r}，压力 {after_snap.pressure!r} PSIA。")

    def shut_all(self) -> ShutResult:
        ts = datetime.now().isoformat(timespec="seconds")
        entries: list[ApplyEntry] = []
        errors: list[str] = []
        if self.read_only:
            return ShutResult(False, "只读安全模式：禁止发送归零/关阀命令。", entries, True, ts)
        if not self.connected:
            return ShutResult(False, "尚未连接，无法归零。", entries, True, ts)

        for device in self.cfg.devices:
            if not device.enabled:
                continue
            try:
                frame = self.bus.shut_device(device)
                entry = self._entry(device, 0.0, frame)
                tolerance = setpoint_tolerance(device, self.cfg.safety.verify_tolerance)
                if entry.readback is not None and abs(entry.readback) > tolerance:
                    entry.error = (
                        f"归零回读 setpoint={entry.readback}，超出容差 {tolerance}"
                    )
                    errors.append(f"{device.id}: {entry.error}")
                if self.cfg.safety.hard_shut:
                    try:
                        self.bus.hold_closed(device)
                    except Exception as exc:
                        entry.error = (
                            (entry.error + "；" if entry.error else "")
                            + f"HC 兜底失败：{exc}"
                        )
                        errors.append(f"{device.id}: HC 兜底失败：{exc}")
                entries.append(entry)
            except Exception as exc:
                # Fall back to closing the valve if S0 cannot be confirmed.
                try:
                    frame = self.bus.hold_closed(device)
                    entry = self._entry(device, 0.0, frame)
                    entry.error = f"S0 失败，已用 HC 关闭阀门：{exc}"
                    errors.append(f"{device.id}: {entry.error}")
                    entries.append(entry)
                    self._log("WARN", f"{device.id}: S0 失败，已发 HC。")
                except Exception as exc2:
                    entries.append(ApplyEntry(
                        device_id=device.id, label=device.label, target=0.0,
                        readback=None, actual=None, unit=device.unit,
                        unit_id=device.unit_id,
                        error=f"S0 失败：{exc}; HC 失败：{exc2}",
                    ))
                    errors.append(f"{device.id}: {exc2}")
                    self._log("ERROR", f"{device.id}: 归零失败：{exc2}")

        for device in self.cfg.devices:
            if device.enabled:
                try:
                    self._poll_one(device)
                except Exception:
                    pass
        self.safe_latch = True
        partial = bool(errors)
        if not entries and not errors:
            msg = "没有可归零的设备。"
            self._log("ERROR", msg)
            return ShutResult(False, msg, entries, False, ts)
        msg = "全部归零完成。" if not partial else "部分归零：" + "；".join(errors[:4])
        self._log("INFO" if not partial else "ERROR", msg)
        return ShutResult(not partial, msg, entries, partial, ts)

    # ------------------------------------------------------------------
    def _take_write_note(self) -> str:
        note = getattr(self.bus, "last_write_note", "") or ""
        if note:
            self.bus.last_write_note = ""
        return note

    def manual_setpoint(self, device_id: str, value: float) -> tuple[bool, str]:
        """Set one device manually, rounded to its advertised precision."""
        if self.read_only:
            msg = "只读安全模式：禁止修改流量或阀门状态。"
            self._log("WARN", msg)
            return False, msg
        if self.safe_latch:
            return False, "安全归零锁已置位；请先确认设备状态后再应用工况。"
        if not self.connected:
            return False, "尚未连接设备。"
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None or not device.enabled:
            return False, f"设备 {device_id} 未启用。"
        try:
            value = float(value)
        except (TypeError, ValueError):
            return False, "手动设定值不是数字。"
        if not math.isfinite(value) or value < 0:
            return False, "手动设定值必须是非负有限数字。"
        # Health first, range second: "设备离线" is the real blocker, and the
        # manual path must not report a missing full-scale for a device that
        # is not even answering.
        snap = self.snapshots.get(device.id)
        if snap is None or not snap.online:
            return False, f"{device.label}: 设备离线，禁止手动写入。"
        if device.full_scale <= 0 or device.max_setpoint <= 0:
            return False, f"{device.label}: 满量程/最大设定未确认，禁止写入。"
        target = round_to_decimals(value, device.decimals)
        limit = min(device.full_scale, device.max_setpoint)
        if target > limit + 1e-12:
            return False, f"{device.label}: 手动值 {target:g} 超出上限 {limit:g}。"
        if snap.critical_status:
            return False, (
                f"{device.label}: 设备状态 {','.join(snap.critical_status)}，"
                "禁止手动写入。"
            )
        if device.gas_check:
            if not snap.gas:
                return False, f"{device.label}: 无法确认回读气体。"
            if not gas_matches(device.gas, snap.gas):
                return False, (
                    f"{device.label}: 回读气体 {snap.gas} 与配置 {device.gas} 不一致。"
                )
        if (device.unit and snap.unit_label
                and not same_unit(snap.unit_label, device.unit)):
            return False, (
                f"{device.label}: 设备单位 {snap.unit_label} 与配置 "
                f"{device.unit} 不一致，禁止按错误刻度写入。"
            )
        if device.unit and not snap.unit_label and device.strict_control_check:
            return False, (
                f"{device.label}: 未能读取设备单位，无法确认 {device.unit} 的写入刻度。"
            )
        if snap.control_variable in PRESSURE_CONTROL:
            return False, (
                f"{device.label}: 当前控制变量是 {snap.control_variable}，不是流量。"
            )
        try:
            frame = self.bus.set_setpoint(device, target)
            readback = frame.setpoint
            tolerance = setpoint_tolerance(device, self.cfg.safety.verify_tolerance)
            if readback is None:
                raise TransportError("写入后没有 setpoint 回读")
            if abs(readback - target) > tolerance:
                raise TransportError(
                    f"回读 setpoint={readback}，目标={target}，超出容差 {tolerance}"
                )
            self._poll_one(device)
        except Exception as exc:
            msg = f"{device.label}: 手动设定失败：{exc}"
            self._log("ERROR", msg)
            return False, msg
        rounded_note = (
            f"（输入 {value:g}，按 {device.decimals} 位精度四舍五入）"
            if abs(value - target) > 1e-12 else ""
        )
        note = self._take_write_note()
        msg = (f"{device.label}: 手动设定 {target:.{device.decimals}f} "
               f"{device.unit}{rounded_note}"
               + (f"；{note}" if note else ""))
        self._log("INFO", msg)
        return True, msg

    # ------------------------------------------------------------------
    def scan(self) -> list[dict[str, Any]]:
        if not self.connected:
            return []
        return self.bus.scan()

    def summary(self) -> dict[str, Any]:
        return {
            "connected": self.connected,
            "read_only": self.read_only,
            "safe_latch": self.safe_latch,
            "online": sum(1 for s in self.snapshot_list() if s.online),
            "total": len(self.snapshot_list()),
            "reconnecting": sum(1 for s in self.snapshot_list() if not s.online),
            "last_condition": self.last_condition.display_name if self.last_condition else "",
        }
