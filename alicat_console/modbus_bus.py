"""Modbus RTU bus: the surface the Engine already drives for ASCII.

The transport is intentionally thin: one request, one reply, no retries
inside a poll (the Engine already retries the next round).  Register
addresses are the manual's addresses (register number - 1) and come from
docs/Modbus-寄存器速查.md.
"""
from __future__ import annotations

import time
from typing import Any, Callable

from .models import AppConfig, DeviceConfig, Frame
from .modbus import (FloatPair, ModbusError, build_read, build_write_multiple,
                     parse_read, parse_write_multiple)
import contextlib

# Register addresses (manual register number - 1).
REG_SETPOINT = 1009
REG_GAS = 1199
REG_STATUS = 1200
REG_READINGS = 1202
READING_COUNT = 20
REG_READING_INFO = 1399
READING_INFO_STRIDE = 12
REG_CMD_ID = 1001
REG_CMD_ARG = 1003
REG_FW_MAJOR = 1089
REG_FW_MINOR = 1090
REG_FW_CUSTOM = 1091
REG_FW_INTERNAL = 1092
REG_SERIAL = 1093

# Appendix A statistic values.
STAT_MASS_FLOW = 5
STAT_VOLUMETRIC_FLOW = 4
STAT_PRESSURE_ABS = 2
STAT_PRESSURE_GAUGE = 6
STAT_PRESSURE_DIFF = 7
STAT_TEMPERATURE = 3

# Command IDs.
CMD_HOLD_VALVE = 6

# Reading offsets for the Set Reading Engineering Units command (65300).
READING_OFFSET_PRESSURE = 2
READING_OFFSET_MASS_FLOW = 7

# Appendix B values; only units the console offers today.
FLOW_UNIT_CODES = {"SCCM": 12, "SLPM": 7, "NLPM": 37, "NCCM": 42,
                   "LPM": 7, "CCM": 12, "CMM": 14, "SCMH": 13,
                   "SLM": 7, "MLPM": 4}
PRESSURE_UNIT_CODES = {"PSIA": 10, "PSI": 10, "KPA": 4}
CMD_TARE = 4


class ModbusRtuTransport:
    """Minimal RTU transport over pyserial; one exchange at a time."""

    def __init__(self, port: str, baud: int = 19200, timeout: float = 0.35):
        import serial

        self.port = port
        self.baud = baud
        self.timeout = timeout
        self._serial = serial.Serial(port=port, baudrate=baud, bytesize=8,
                                     parity="N", stopbits=1, timeout=timeout,
                                     write_timeout=timeout)

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self._serial.close()

    def exchange(self, frame: bytes) -> bytes:
        self._serial.reset_input_buffer()
        self._serial.write(frame)
        self._serial.flush()
        header = self._serial.read(3)
        if len(header) < 3:
            raise ModbusError("应答超时（头部不足）：" + header.hex())
        if header[1] & 0x80:
            return header + self._serial.read(2)
        if header[1] == 0x03:
            return header + self._serial.read(header[2] + 2)
        return header + self._serial.read(5)


class ModbusBus:
    """Engine-facing bus using the optimized Modbus reading block."""

    def __init__(self, cfg: AppConfig, raw_logger=None, read_only: bool = False,
                 transport_factory: Callable[[Any], Any] | None = None,
                 tick: float = 0.02):
        self.cfg = cfg
        self.raw_logger = raw_logger
        self.read_only = bool(read_only)
        self.port_errors: dict[str, str] = {}
        self.last_write_note = ""
        self._factory = transport_factory
        self._tick = tick
        self._transports: dict[str, Any] = {}
        self._types: dict[str, list[int]] = {}

    # -- ports ---------------------------------------------------------
    def _port_cfg(self, device: DeviceConfig):
        return next((p for p in self.cfg.ports if p.id == device.port_id), None)

    def _transport(self, device: DeviceConfig):
        if device.port_id in self._transports:
            return self._transports[device.port_id]
        port_cfg = self._port_cfg(device)
        if port_cfg is None:
            raise ModbusError("设备未绑定串口：" + device.port_id)
        try:
            if self._factory is not None:
                transport = self._factory(port_cfg)
            else:
                transport = ModbusRtuTransport(port_cfg.port, port_cfg.baud)
        except Exception as exc:
            self.port_errors[device.port_id] = str(exc)
            raise ModbusError("打开串口失败：" + str(exc))
        self.port_errors.pop(device.port_id, None)
        self._transports[device.port_id] = transport
        return transport

    def connect(self) -> None:
        for device in self.cfg.devices:
            if getattr(device, "enabled", True):
                self._transport(device)

    def disconnect(self) -> None:
        for transport in self._transports.values():
            close = getattr(transport, "close", None)
            if callable(close):
                close()
        self._transports.clear()

    def set_read_only(self, flag: bool) -> None:
        self.read_only = bool(flag)

    # -- addressing ----------------------------------------------------
    @staticmethod
    def slave_address(device: DeviceConfig) -> int:
        explicit = int(getattr(device, "slave_address", 0) or 0)
        if explicit:
            return explicit
        # Alicat's Modbus RTU default is slave 1 for every unit; the ASCII
        # unit letter (A/B/E...) does not select the Modbus address.  The
        # bench probe on 2026-11-23 found the CH4 unit (ASCII B) answering at 1.
        return 1

    def _read(self, device: DeviceConfig, address: int, count: int) -> list[int]:
        unit = self.slave_address(device)
        last: Exception | None = None
        for attempt in range(2):
            try:
                reply = self._transport(device).exchange(
                    build_read(unit, address, count))
                return parse_read(reply, unit, count)
            except ModbusError as exc:
                last = exc
                time.sleep(0.12)
        raise last if last is not None else ModbusError('read failed')

    def _write(self, device: DeviceConfig, address: int, values: list[int]) -> None:
        unit = self.slave_address(device)
        last: Exception | None = None
        for attempt in range(2):
            try:
                reply = self._transport(device).exchange(
                    build_write_multiple(unit, address, values))
                parse_write_multiple(reply, unit, address, len(values))
                return
            except ModbusError as exc:
                last = exc
                time.sleep(0.12)
        raise last if last is not None else ModbusError('write failed')

    # -- readings ------------------------------------------------------
    def _reading_types(self, device: DeviceConfig) -> list[int]:
        cached = self._types.get(device.id)
        if cached is not None:
            return cached
        types: list[int] = []
        for index in range(READING_COUNT):
            address = REG_READING_INFO + READING_INFO_STRIDE * index
            types.append(self._read(device, address, 1)[0])
        self._types[device.id] = types
        return types

    def _reading_types_span(self, device: DeviceConfig) -> list[int]:
        cached = self._types.get(device.id)
        if cached is not None:
            return cached
        # Reading N type lives 12 registers after the previous one: one span
        # of 115 registers would exceed the FC03 limit, so read two.
        types: list[int] = []
        for start in (REG_READING_INFO, REG_READING_INFO + 10 * READING_INFO_STRIDE):
            count = 10 * READING_INFO_STRIDE
            registers = self._read(device, start, count)
            types.extend(registers[index * READING_INFO_STRIDE]
                         for index in range(10))
        self._types[device.id] = types
        return types

    @staticmethod
    def _index_of(types: list[int], wanted: tuple[int, ...]) -> int | None:
        for index, value in enumerate(types):
            if value in wanted:
                return index
        return None

    @staticmethod
    def _finite(value: float) -> float | None:
        if value != value:
            return None
        if value in (float("inf"), float("-inf")):
            return None
        return value

    def poll_device(self, device: DeviceConfig) -> Frame:
        registers = self._read(device, REG_READINGS, READING_COUNT * 2)
        values = [FloatPair(registers[index * 2], registers[index * 2 + 1]).value()
                  for index in range(READING_COUNT)]
        setpoint = FloatPair(*self._read(device, REG_SETPOINT, 2)).value()
        types = self._reading_types_span(device)
        pressure_idx = self._index_of(types, (STAT_PRESSURE_ABS, STAT_PRESSURE_GAUGE,
                                             STAT_PRESSURE_DIFF))
        temp_idx = self._index_of(types, (STAT_TEMPERATURE,))
        vol_idx = self._index_of(types, (STAT_VOLUMETRIC_FLOW,))
        mass_idx = self._index_of(types, (STAT_MASS_FLOW,))

        def at(index: int | None) -> float | None:
            if index is None or index >= len(values):
                return None
            return self._finite(values[index])

        numeric = [at(pressure_idx) or 0.0, at(temp_idx) or 0.0,
                   at(vol_idx) or 0.0, at(mass_idx) or 0.0,
                   self._finite(setpoint) or 0.0]
        status_bits = self._read(device, REG_STATUS, 2)
        bits = (status_bits[0] << 16) | status_bits[1]
        status: list[str] = []
        for bit, code in ((16, "MOV"), (64, "POV"), (256, "HLD"), (512, "ERR")):
            if bits & bit:
                status.append(code)
        raw = "modbus " + " ".join("" if value is None else f"{value:.3f}"
                                   for value in numeric)
        return Frame(unit_id=device.unit_id, numeric=numeric, gas=device.gas,
                     status=status, raw=raw)

    # -- writes --------------------------------------------------------
    def _check_write(self) -> None:
        if self.read_only:
            raise ModbusError("只读模式：拒绝写设备")

    def set_setpoint(self, device: DeviceConfig, value: float) -> Frame:
        self._check_write()
        pair = FloatPair.from_value(float(value))
        self._write(device, REG_SETPOINT, [pair.high, pair.low])
        self.last_write_note = "modbus setpoint " + f"{value:.4g}"
        return self.poll_device(device)

    def command(self, device: DeviceConfig, command_id: int, argument: int = 0,
                timeout: float = 1.0) -> int:
        self._check_write()
        self._write(device, REG_CMD_ID,
                    [(command_id >> 16) & 0xFFFF, command_id & 0xFFFF,
                     (argument >> 16) & 0xFFFF, argument & 0xFFFF])
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            regs = self._read(device, REG_CMD_ID, 8)
            current_id = (regs[0] << 16) | regs[1]
            status = (regs[4] << 16) | regs[5]
            result = (regs[6] << 16) | regs[7]
            if current_id != command_id or status == 1:
                time.sleep(self._tick)
                continue
            if status != 0:
                raise ModbusError("命令 " + str(command_id) + " 失败：状态 "
                                  + str(status), status)
            return result
        raise ModbusError("命令 " + str(command_id) + " 超时未完成")

    def hold_closed(self, device: DeviceConfig) -> Frame:
        self.command(device, CMD_HOLD_VALVE, 1)
        return self.poll_device(device)

    def cancel_hold(self, device: DeviceConfig) -> Frame:
        self.command(device, CMD_HOLD_VALVE, 0)
        return self.poll_device(device)

    def shut_device(self, device: DeviceConfig) -> Frame:
        self.set_setpoint(device, 0.0)
        self.command(device, CMD_HOLD_VALVE, 1)
        return self.poll_device(device)

    def tare_device(self, device: DeviceConfig) -> str:
        """FlowVision CODA SpecialCommand(4, 1): old-style 2-register write.

        FlowVision writes command ID and argument as two contiguous ushorts
        at PDU address 999 (device registers 1000/1001), then waits and polls
        the tare-running bit instead of trusting the generic status block.
        """
        self._check_write()
        self._write(device, 999, [CMD_TARE, 1])
        time.sleep(0.5)
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            # Device status is registers 1201–1202; the bus passes PDU
            # addresses, so 1200 is the correct start (FlowVision's
            # CODADevice.Read subtracts one for the same reason).
            regs = self._read(device, 1200, 2)
            if not any(bool(value) for value in regs):
                return "tare ok"
            time.sleep(0.5)
        raise ModbusError("调零 15 s 内未结束（寄存器 1201–1202 一直为运行中）")

    def set_gas(self, device: DeviceConfig, gas_name: str) -> Frame:
        raise ModbusError("Modbus 下的改气体命令尚未实现（避免误写 EEPROM）")

    def set_units(self, device: DeviceConfig, unit: str) -> str:
        # Same capability fact as the ASCII bus: instruments have no unit
        # write.  Kept here only so callers get an explicit refusal.
        raise ModbusError(
            "设备不支持写单位：所有机型都没有单位写入命令；"
            "软件里的单位只是显示/换算，下发值始终按设备单位换算。")
        """Change one reading's engineering units (command 65300 + offset)."""
        name = (unit or "").strip().upper()
        offset = None
        code = None
        if name in FLOW_UNIT_CODES:
            offset = READING_OFFSET_MASS_FLOW
            code = FLOW_UNIT_CODES[name]
        elif name in PRESSURE_UNIT_CODES:
            offset = READING_OFFSET_PRESSURE
            code = PRESSURE_UNIT_CODES[name]
        if code is None:
            raise ModbusError("Modbus 下未知单位：" + repr(unit))
        self.command(device, 65300 + offset, code)
        return name

    def detect_setpoint_dialect(self, device: DeviceConfig) -> str:
        return "text"

    # -- identity ------------------------------------------------------
    def read_info(self, device: DeviceConfig, timeout_ms: int = 320) -> dict[str, Any]:
        out: dict[str, Any] = {"supported": {}, "errors": {}}
        try:
            regs = self._read(device, REG_FW_MAJOR, 4)
            out["firmware"] = f"{regs[0]}v{regs[1]:02d}"
            out["supported"]["firmware"] = True
        except Exception as exc:
            out["firmware"] = ""
            out["supported"]["firmware"] = False
            out["errors"]["firmware"] = str(exc)
        try:
            regs = self._read(device, REG_SERIAL, 2)
            out["serial"] = str((regs[0] << 16) | regs[1])
            out["supported"]["serial"] = True
        except Exception as exc:
            out["serial"] = ""
            out["supported"]["serial"] = False
            out["errors"]["serial"] = str(exc)
        return out

    def read_manufacturer(self, device: DeviceConfig, timeout_ms: int = 1200) -> list[str]:
        return []

    def read_data_table(self, device: DeviceConfig, timeout_ms: int = 600) -> list[str]:
        return []

    def scan(self) -> list[dict[str, Any]]:
        """Sweep slave addresses A-Z on every Modbus port; read-only."""
        found: list[dict[str, Any]] = []
        for port_cfg in self.cfg.ports:
            if getattr(port_cfg, "protocol", "ascii").lower() != "modbus":
                continue
            for index in range(1, 27):
                probe = DeviceConfig(id="probe", label="probe", gas="",
                                     port_id=port_cfg.id,
                                     unit_id=chr(ord("A") + index - 1),
                                     slave_address=index)
                try:
                    if self._factory is not None and port_cfg.id not in self._transports:
                        self._transports[port_cfg.id] = self._factory(port_cfg)
                    regs = self._read(probe, REG_FW_MAJOR, 4)
                except Exception:
                    continue
                found.append({"port_id": port_cfg.id,
                              "port": port_cfg.port,
                              "unit_id": probe.unit_id,
                              "raw": f"modbus {regs[0]}v{regs[1]:02d}"})
        return found
