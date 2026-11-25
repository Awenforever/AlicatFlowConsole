"""Real hardware bus: one transport per COM port, one device map."""
from __future__ import annotations

from typing import Any

from .models import AppConfig, DeviceConfig, Frame, PortConfig
from .protocol import (
    build_default_unit,
    build_pressure_tare,
    build_cancel_hold, build_control_variable, build_firmware,
    build_hold_closed, build_poll, build_setpoint, build_setpoint_counts,
    build_setpoint_query,
    build_data_frame_query, build_manufacturer, build_shut, build_tare,
    parse_frame,
)
from .errors import ReadOnlyViolation, TransportError
from .protocol import ProtocolError, UnitMismatchError
from .transport import (
    RawLogger, SerialTransport, list_serial_port_info, resolve_port_name,
)


class AlicatBus:
    # Class-level default so a bus built without __init__ (tests, tools)
    # still refuses writes unless it explicitly left read-only mode.
    read_only = True

    def __init__(self, cfg: AppConfig, raw_logger: RawLogger | None = None,
                 read_only: bool = False):
        self.cfg = cfg
        self.raw_logger = raw_logger
        self.read_only = read_only
        self.transports: dict[str, SerialTransport] = {}
        self.port_names: dict[str, str] = {}
        self.port_errors: dict[str, str] = {}
        self.connected = False
        self._device_by_id = {d.id: d for d in cfg.devices}
        # Set when a write reply was damaged but read-back confirmed the value.
        self.last_write_note = ""
        self._streaming: set[str] = set()

    def connect(self) -> None:
        if self.connected:
            return
        used_ports = {d.port_id for d in self.cfg.devices if d.enabled}
        if not used_ports:
            raise TransportError("没有启用的设备/串口。")
        self.transports.clear()
        self.port_names.clear()
        self.port_errors.clear()
        for port_id in used_ports:
            port_cfg = next((p for p in self.cfg.ports if p.id == port_id), None)
            if port_cfg is None:
                self.port_errors[port_id] = f"设备引用了不存在的串口 {port_id}"
                continue
            # Keep a transport even when the initial open fails, so the
            # engine can retry after USB replug without rebuilding the app.
            # The session sink takes (port_id, direction, text); the transport
            # only knows the direction.  Passing the raw callable straight
            # through raised TypeError on every frame and the except around
            # it swallowed that, which is why 通信原帧 stayed empty.
            sink = None
            if self.raw_logger is not None:
                def sink(direction: str, text: str, _pid=port_id) -> None:
                    self.raw_logger(_pid, direction, text)
            transport = SerialTransport(
                port_cfg, sink, read_only=self.read_only
            )
            self.transports[port_id] = transport
            try:
                transport.open()
                self.port_names[port_id] = transport.resolved_port
            except Exception as exc:
                self.port_errors[port_id] = str(exc)
        self.connected = True

    def _check_write(self) -> None:
        if self.read_only:
            raise ReadOnlyViolation(
                "只读安全模式：禁止修改流量、阀门或设备设置。"
            )

    def disconnect(self) -> None:
        for t in list(self.transports.values()):
            t.close()
        self.transports.clear()
        self.port_names.clear()
        self.connected = False

    def _transport(self, device: DeviceConfig) -> SerialTransport:
        if not self.connected:
            raise TransportError("尚未连接")
        try:
            return self.transports[device.port_id]
        except KeyError as exc:
            raise TransportError(f"设备 {device.id} 的串口未打开") from exc

    def set_read_only(self, flag: bool) -> None:
        """Flip the write latch on the live link.

        Restarting the worker for this used to drop every serial port for no
        reason; the flag alone is enough to refuse writes.
        """
        self.read_only = bool(flag)
        for transport in self.transports.values():
            transport.read_only = bool(flag)

    def poll_device(self, device: DeviceConfig) -> Frame:
        t = self._transport(device)
        # A poll repeats every 200 ms, so retrying it inside the same round only
        # makes one silent unit hold the bus: with retries=2 and a 450 ms
        # timeout the other devices on the same port waited 1.35 s per round.
        # One attempt per round; the next round is the retry.
        last_exc: Exception | None = None
        for _ in range(3):
            line = t.transact(build_poll(device.unit_id), retries=0)
            try:
                return parse_frame(line, device.unit_id, device.setpoint_index)
            except (UnitMismatchError, ProtocolError) as exc:
                # A device that answered is alive; the answer itself was
                # damaged (a cheap USB bridge can drop, insert or flip a byte).
                # Two more reads cost a few milliseconds and keep a healthy
                # meter from being declared offline or, worse, from reporting a
                # gas that is actually a mangled frame.
                last_exc = exc
                continue
        raise last_exc if last_exc is not None else TransportError("轮询失败")

    def _guard_setpoint(self, device: DeviceConfig, value: float) -> None:
        """Refuse a value the device cannot physically take.

        This is the last gate before bytes leave the process and it knows
        nothing about Excel, mappings or unit declarations: whatever the
        caller believes, the number sent must sit inside the meter's own range.
        """
        import math

        full_scale = float(device.full_scale or 0.0)
        max_setpoint = float(device.max_setpoint or 0.0)
        limit = min(full_scale, max_setpoint) if max_setpoint > 0 else full_scale
        if full_scale <= 0 or limit <= 0:
            raise TransportError(
                f"{device.label}: 满量程/最大设定未确认（{full_scale}, "
                f"{max_setpoint}），拒绝写入")
        if not math.isfinite(value) or value < 0:
            raise TransportError(
                f"{device.label}: 设定值 {value!r} 不是非负有限数，拒绝写入")
        if value > limit + 1e-9:
            raise TransportError(
                f"{device.label}: 设定值 {value:g} 超出 0–{limit:g} "
                f"{device.unit}，拒绝写入")

    def set_setpoint(self, device: DeviceConfig, value: float) -> Frame:
        self._check_write()
        self._guard_setpoint(device, float(value))
        t = self._transport(device)
        if (device.setpoint_mode or "text").strip().lower() == "counts":
            command = build_setpoint_counts(
                device.unit_id, value, device.full_scale,
                device.setpoint_counts or 64000.0)
        else:
            command = build_setpoint(device.unit_id, value, device.decimals)
        # A setpoint write goes out exactly once.  Retrying it because the
        # reply was damaged would repeat a command the device may already have
        # applied, which is the one thing this rig must never do.
        try:
            line = t.transact(command, retries=0)
            return parse_frame(line, device.unit_id, device.setpoint_index)
        except (ProtocolError, UnitMismatchError, TransportError) as exc:
            # The command may still have landed.  Ask the device what its
            # setpoint is now instead of sending the value a second time.
            frame = parse_frame(
                t.transact(build_poll(device.unit_id), retries=0),
                device.unit_id, device.setpoint_index)
            settled = frame.setpoint
            if settled is not None and abs(float(settled) - float(value)) \
                    <= max(abs(float(value)) * 0.02, 10 ** -device.decimals):
                self.last_write_note = (
                    f"回包损坏（{exc}），回读设定值 {settled} 已生效，未重发")
                return frame
            raise TransportError(
                f"设定值写入未确认：回读 {settled}，期望 {value}；未重发")

    def set_gas(self, device: DeviceConfig, gas_name: str) -> Frame:
        """Change the calibrated gas and prove it took by reading the frame."""
        self._check_write()
        from .gases import gas_id

        gas = (gas_name or "").strip()
        identifier = gas_id(gas)
        if identifier is None:
            raise TransportError(f"{gas!r} 不在气体表里，无法写入")
        register = int(device.gas_register or 0)
        if register <= 0:
            raise TransportError(
                f"{device.label}: 未配置气体寄存器，拒绝写入")
        transport = self._transport(device)
        # FlowVision's own wire format puts a space between the unit letter
        # and $$W; without it the instrument silently ignores the command.
        from .protocol import build_register_write
        transport.transact(build_register_write(device.unit_id, register,
                                                identifier), retries=0)
        # The data frame carries the gas the meter now uses: that is the proof.
        frame = self.poll_device(device)
        if frame.gas and frame.gas.strip().upper() != gas.upper():
            raise TransportError(
                f"{device.label}: 写入 {gas}({identifier}) 后回读为 "
                f"{frame.gas!r}，气体未生效")
        return frame

    def shut_device(self, device: DeviceConfig) -> Frame:
        self._check_write()
        t = self._transport(device)
        line = t.transact(build_shut(
            device.unit_id, getattr(device, "setpoint_mode", "text"),
            getattr(device, "full_scale", 0.0)))
        return parse_frame(line, device.unit_id, device.setpoint_index)

    def hold_closed(self, device: DeviceConfig) -> Frame:
        self._check_write()
        t = self._transport(device)
        line = t.transact(build_hold_closed(device.unit_id))
        return parse_frame(line, device.unit_id, device.setpoint_index)

    def cancel_hold(self, device: DeviceConfig) -> Frame:
        self._check_write()
        t = self._transport(device)
        line = t.transact(build_cancel_hold(device.unit_id))
        return parse_frame(line, device.unit_id, device.setpoint_index)


    def set_units(self, device: DeviceConfig, unit: str) -> str:
        # Capability fact, not a policy choice: no Alicat unit accepts a unit
        # write.  Display units are software-only; every value sent to the
        # instrument is first converted into the device's own unit.
        raise TransportError(
            "设备不支持写单位：所有机型都没有单位写入命令；"
            "软件里的单位只是显示/换算，下发值始终按设备单位换算。")
        """Ask the instrument to switch engineering units.

        Returns the raw reply so the caller can decide what to verify; the
        authoritative check is a follow-up LS read, not this echo.
        """
        self._check_write()
        from .units import fps_target

        group, code = fps_target(unit)
        t = self._transport(device)
        return t.transact(build_default_unit(device.unit_id, group, code))

    def start_stream(self, device: DeviceConfig) -> None:
        """Put one unit into streaming mode (danger tier, always restored)."""
        self._check_write()
        t = self._transport(device)
        t.transact(f"{device.unit_id}@=@", retries=0)
        self._streaming.add(device.id)

    def stop_stream(self, device: DeviceConfig) -> None:
        """Restore the unit id after streaming; safe to call twice."""
        self._check_write()
        t = self._transport(device)
        try:
            t.transact(f"@@={device.unit_id}", retries=0)
        except Exception:
            # A second attempt costs nothing and is the only way back from a
            # unit that is still addressed as @.
            try:
                t.transact(f"@@={device.unit_id}", retries=0)
            except Exception:
                raise
        finally:
            self._streaming.discard(device.id)

    def streaming_devices(self) -> set[str]:
        return set(self._streaming)

    def detect_setpoint_dialect(self, device: DeviceConfig) -> str:
        """Decide whether this unit takes a text setpoint or a raw count.

        VE is answered by the 10v23 family and rejected by the GP07 units
        (A/E, 2011).  The probe is read-only, so it is safe to run on connect
        instead of hard-coding a dialect per Unit ID.
        """
        from .protocol import build_firmware

        t = self._transport(device)
        try:
            reply = t.transact(build_firmware(device.unit_id), retries=0)
        except Exception:
            return "counts"
        text = (reply or "").strip()
        if text.startswith("?") or not text:
            return "counts"
        return "text" if any(ch.isdigit() for ch in text) else "counts"

    def read_info(self, device: DeviceConfig,
                  timeout_ms: int = 320) -> dict[str, Any]:
        """Ask VE / LV / LS for identity; never stall on a firmware that lacks them.

        Some Alicat firmware answers only the poll and ??D*; VE/LV/LS go
        unanswered. With the normal retry profile that cost ~4 s per device, so
        these reads use one attempt and a short timeout, and the caller is told
        which commands the instrument actually supports.
        """
        t = self._transport(device)
        out: dict[str, Any] = {"supported": {}, "errors": {}}
        for key, command in (
            ("firmware", build_firmware(device.unit_id)),
            ("control", build_control_variable(device.unit_id)),
            ("setpoint", build_setpoint_query(device.unit_id)),
        ):
            try:
                answer = t.transact(command, timeout_ms=timeout_ms, retries=0)
                out[key] = answer
                out["supported"][key] = bool(answer.strip())
            except Exception as exc:
                out[key] = ""
                out["supported"][key] = False
                out["errors"][key] = str(exc)
        return out

    def tare_device(self, device: DeviceConfig) -> str:
        """Send the zero/tare command; the engine owns every precondition."""
        self._check_write()
        # A tare writes EEPROM and the instrument may not answer until it has
        # finished, so this is the 1200 ms "table command" class, not the
        # 450 ms poll class.
        return self._transport(device).transact(build_tare(device.unit_id),
                                               timeout_ms=1500, retries=0)

    def tare_pressure(self, device: DeviceConfig) -> str:
        """Re-zero the pressure sensor: $$P (FlowVision Pressure.Tare).

        Separate from the flow tare on purpose: a flow-meter transducer and
        its pressure sensor drift independently.
        """
        self._check_write()
        return self._transport(device).transact(
            build_pressure_tare(device.unit_id), timeout_ms=1500, retries=0)

    def read_manufacturer(self, device: DeviceConfig,
                          timeout_ms: int = 1200) -> list[str]:
        """Read the ??M* nameplate block (model, serial, firmware)."""
        t = self._transport(device)
        return t.transact_lines(
            build_manufacturer(device.unit_id),
            timeout_ms=timeout_ms, max_lines=12, quiet_ms=200,
        )

    def read_data_table(self, device: DeviceConfig,
                        timeout_ms: int = 1200) -> list[str]:
        """Fetch the ??D* capability table (multi-line) for one device.

        This is the only identity source a GP07 device answers, and it carries
        each variable's engineering unit.  Slow by nature (~1.5 KB of text), so
        call it at connect time, not in the poll loop.
        """
        t = self._transport(device)
        return t.transact_lines(
            build_data_frame_query(device.unit_id),
            timeout_ms=timeout_ms, max_lines=44, quiet_ms=260,
        )

    def scan(self) -> list[dict[str, Any]]:
        """Poll A-Z on every open port and report raw responses.

        This is intentionally read-only. It never changes unit IDs or gas.
        """
        found: list[dict[str, Any]] = []
        for port_id, transport in self.transports.items():
            for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                try:
                    line = transport.transact(letter, timeout_ms=180, retries=0)
                except Exception:
                    continue
                found.append({
                    "port_id": port_id,
                    "port": transport.resolved_port,
                    "unit_id": letter,
                    "raw": line,
                })
        return found
