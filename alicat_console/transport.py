"""Serial transport with explicit request/response serialization.

Alicat devices expect one command at a time. The official primer warns that
sending the next command before the previous response returns can mix frames.
This module owns one lock per COM port and never pipelines commands.
"""
from __future__ import annotations

import re
import threading
import time
from typing import Any, Callable

import serial
from serial.tools import list_ports

from .errors import (
    PortBusyError, PortNotFoundError, ReadOnlyViolation, TransportError,
)
from .models import PortConfig


RawLogger = Callable[[str, str], None]
_READ_ONLY_COMMAND = re.compile(
    r"^[A-Z](?:VE|LV|LS|\?\?D\*|\?\?M\*|\$\$R\d{1,3})?$", re.IGNORECASE
)


def is_read_only_command(command: str) -> bool:
    return bool(_READ_ONLY_COMMAND.match((command or "").strip()))


def list_serial_port_info() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in list_ports.comports():
        out.append({
            "device": p.device,
            "description": p.description or "",
            "hwid": p.hwid or "",
            "vid": p.vid,
            "pid": p.pid,
            "serial_number": p.serial_number or "",
            "manufacturer": p.manufacturer or "",
            "product": p.product or "",
            "location": p.location or "",
        })
    return out


def _hex4(value: int | None) -> str:
    return f"{value:04X}" if value is not None else ""


def resolve_port_name(cfg: PortConfig) -> str:
    if cfg.port.strip():
        return cfg.port.strip()
    infos = list_serial_port_info()
    matches: list[dict[str, Any]] = []
    for info in infos:
        if cfg.vid and _hex4(info.get("vid")).upper() != cfg.vid.strip().upper():
            continue
        if cfg.pid and _hex4(info.get("pid")).upper() != cfg.pid.strip().upper():
            continue
        if cfg.serial_number and cfg.serial_number.strip() != str(info.get("serial_number", "")).strip():
            continue
        if cfg.description:
            hay = " ".join(str(info.get(k, "")) for k in ("description", "product", "manufacturer")).lower()
            if cfg.description.strip().lower() not in hay:
                continue
        matches.append(info)
    if len(matches) == 1:
        return str(matches[0]["device"])
    if not matches:
        available = ", ".join(
            f"{i['device']} ({i['description']})" for i in infos
        ) or "无"
        raise PortNotFoundError(
            f"串口 {cfg.id} 找不到匹配设备；当前可用端口：{available}"
        )
    names = ", ".join(str(m["device"]) for m in matches)
    raise PortNotFoundError(
        f"串口 {cfg.id} 匹配到多个设备（{names}）；请填写明确的 COM 口或 USB 序列号。"
    )


class SerialTransport:
    def __init__(self, cfg: PortConfig, raw_logger: RawLogger | None = None,
                 read_only: bool = False):
        self.cfg = cfg
        self.raw_logger = raw_logger
        self.read_only = read_only
        self.ser: serial.Serial | None = None
        self._lock = threading.RLock()
        self.resolved_port = ""
        self.last_error = ""
        # Frames that arrived with junk bytes before the unit letter.
        self.stray_bytes = 0

    @property
    def is_open(self) -> bool:
        return bool(self.ser and self.ser.is_open)

    def open(self) -> None:
        with self._lock:
            if self.is_open:
                return
            name = resolve_port_name(self.cfg)
            self.resolved_port = name
            try:
                self.ser = serial.Serial(
                    port=name,
                    baudrate=int(self.cfg.baud),
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=0.02,
                    write_timeout=1.0,
                    xonxoff=False,
                    rtscts=False,
                    dsrdtr=False,
                )
            except serial.SerialException as exc:
                text = str(exc)
                if "Access is denied" in text or "拒绝访问" in text or "PermissionError" in text:
                    raise PortBusyError(
                        f"{name} 被其他程序占用。请关闭 FlowVision、PuTTY 或其他串口程序。"
                    ) from exc
                raise TransportError(f"打开 {name} 失败：{text}") from exc
            self._log("OPEN", f"{name} @ {self.cfg.baud} 8N1")
            # A short settle time helps some USB-serial adapters after open.
            time.sleep(0.05)
            try:
                self.ser.reset_input_buffer()
                self.ser.reset_output_buffer()
            except serial.SerialException:
                pass

    def close(self) -> None:
        with self._lock:
            if self.ser:
                try:
                    self.ser.close()
                except Exception:
                    pass
            self.ser = None

    def _log(self, direction: str, text: str) -> None:
        if self.raw_logger:
            try:
                self.raw_logger(direction, text)
            except Exception:
                pass

    @staticmethod
    def resync_line(line: str, unit: str) -> tuple[str, bool]:
        """Drop stray bytes before a frame's own unit letter.

        Cheap USB-serial bridges occasionally prepend one byte to an otherwise
        perfect answer ("wF +014.82 ... C2H4").  Treating that as a wrong unit
        makes a healthy meter look offline every few minutes, so the frame is
        re-aligned on the unit we asked for instead.
        """
        if not line or not unit:
            return line, False
        if line[0] == unit:
            return line, False
        index = line.find(unit)
        while index != -1:
            tail = line[index:]
            if len(tail) > 1 and tail[1] in " +-":
                return tail, True
            index = line.find(unit, index + 1)
        return line, False

    def _read_line(self, timeout_s: float) -> str:
        assert self.ser is not None
        deadline = time.monotonic() + timeout_s
        data = bytearray()
        saw_terminator = False
        while time.monotonic() < deadline:
            try:
                chunk = self.ser.read(1)
            except serial.SerialException as exc:
                raise TransportError(f"读取串口失败：{exc}") from exc
            if not chunk:
                continue
            data.extend(chunk)
            if chunk in (b"\r", b"\n"):
                saw_terminator = True
                break
            if len(data) > 2048:
                raise TransportError("响应过长，疑似串口噪声或错误设备")
        if not data:
            raise TransportError(f"等待响应超时（{timeout_s:.2f}s）")
        if not saw_terminator:
            # Half a frame is worse than none: parsing it would invent values
            # from the fields that happened to arrive.
            try:
                self.ser.reset_input_buffer()
            except Exception:
                pass
            raise TransportError(
                f"响应不完整（收到 {len(data)} 字节但没有结束符）")
        # Consume the second half of CRLF if it is immediately available.
        if saw_terminator and self.ser.in_waiting:
            try:
                extra = self.ser.read(1)
                if extra not in (b"\n", b"\r"):
                    # Do not silently eat a real byte; stash it is not possible
                    # with pyserial, so report it for diagnostics.
                    self._log("RX", "<unexpected byte after terminator: " + repr(extra) + ">")
            except serial.SerialException:
                pass
        return data.decode("ascii", errors="replace").strip()

    def probe(self, command: str, timeout_ms: int = 150) -> str | None:
        """Single read-only probe that keeps the port open on a timeout.

        Used by discovery: a missing Unit ID must not churn the serial handle
        26 times.  Exceptions are returned as None; the caller records them.
        """
        if self.read_only and not is_read_only_command(command):
            raise ReadOnlyViolation(
                f"只读安全模式禁止写入命令：{command!r}。"
            )
        timeout_s = max(0.05, timeout_ms / 1000.0)
        with self._lock:
            try:
                if not self.is_open:
                    self.open()
                assert self.ser is not None
                self.ser.reset_input_buffer()
                self.ser.write((command + "\r").encode("ascii", errors="strict"))
                self.ser.flush()
                return self._read_line(timeout_s)
            except (TransportError, serial.SerialException, OSError) as exc:
                self.last_error = str(exc)
                try:
                    if self.ser:
                        self.ser.reset_input_buffer()
                except Exception:
                    pass
                return None

    def transact_lines(self, command: str, timeout_ms: int | None = None,
                       max_lines: int = 44, quiet_ms: int = 260) -> list[str]:
        """Read a multi-line answer (the ??D* capability table).

        Devices that lack VE/LV/LS still answer ??D*, and that table is the
        authoritative source for their units and ranges.  It must not go
        through _read_line: that helper stops at the first CR (truncating the
        table) and drops the byte that follows a terminator (which is the
        first character of the next row).
        """
        if self.read_only and not is_read_only_command(command):
            raise ReadOnlyViolation(
                f"只读安全模式禁止写入命令：{command!r}。"
            )
        timeout_s = max(0.05, (timeout_ms or self.cfg.timeout_ms) / 1000.0)
        quiet_s = max(0.02, quiet_ms / 1000.0)
        with self._lock:
            if not self.is_open:
                self.open()
            assert self.ser is not None
            try:
                self.ser.reset_input_buffer()
                self._log("TX", command)
                self.ser.write((command + "\r").encode("ascii", errors="strict"))
                self.ser.flush()
                buf = bytearray()
                started = time.monotonic()
                last_rx = 0.0
                while True:
                    waiting = self.ser.in_waiting
                    if waiting:
                        buf.extend(self.ser.read(waiting))
                        last_rx = time.monotonic()
                        if len(buf) > 65536:
                            raise TransportError("数据表响应过长，疑似串口噪声")
                        continue
                    now = time.monotonic()
                    # Finished when the device has gone quiet after sending
                    # something, or when the overall budget is spent.
                    if buf and (now - last_rx) >= quiet_s:
                        break
                    if not buf and (now - started) >= timeout_s:
                        raise TransportError(
                            f"等待响应超时（{timeout_s:.2f}s）")
                    time.sleep(0.01)
                text = buf.decode("ascii", errors="replace")
                # The capability table is padded with control bytes (0x08 is
                # common) for the LCD layout; they would end up inside the
                # variable names and make every lookup miss.
                text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ",
                              text)
                lines = [re.sub(r"\s+", " ", row).strip()
                         for row in re.split(r"[\r\n]+", text)]
                lines = [row for row in lines if row]
                if not lines:
                    raise TransportError("设备返回空响应")
                for row in lines:
                    self._log("RX", row)
                return lines[:max_lines]
            except (TransportError, serial.SerialException, OSError) as exc:
                self.last_error = str(exc)
                raise TransportError(f"命令 {command!r} 失败：{exc}") from exc

    def transact(self, command: str, timeout_ms: int | None = None,
                 retries: int | None = None) -> str:
        if self.read_only and not is_read_only_command(command):
            raise ReadOnlyViolation(
                f"只读安全模式禁止写入命令：{command!r}。"
                "只允许轮询、VE/LV/LS 和 ??D*/??M* 查询。"
            )
        timeout_s = max(0.05, (timeout_ms or self.cfg.timeout_ms) / 1000.0)
        attempts = max(1, (retries if retries is not None else self.cfg.retries) + 1)
        last_exc: Exception | None = None

        unit = command[:1].upper()
        for attempt in range(1, attempts + 1):
            with self._lock:
                try:
                    if not self.is_open:
                        self.open()
                    assert self.ser is not None
                    # The device must see one complete command, then answer.
                    self.ser.reset_input_buffer()
                    payload = command + "\r"
                    self._log("TX", command)
                    self.ser.write(payload.encode("ascii", errors="strict"))
                    self.ser.flush()
                    response = self._read_line(timeout_s)
                    self._log("RX", response)
                    if not response:
                        raise TransportError("空响应")
                    repaired, changed = self.resync_line(response, unit)
                    if changed:
                        self._log("RX", f"<re-aligned on {unit}: {repaired}>")
                        self.stray_bytes += 1
                    return repaired
                except (TransportError, serial.SerialException, OSError) as exc:
                    last_exc = exc
                    self.last_error = str(exc)
                    try:
                        if self.ser:
                            self.ser.close()
                    except Exception:
                        pass
                    self.ser = None
                    if attempt < attempts:
                        time.sleep(0.08 * attempt)
        raise TransportError(f"命令 {command!r} 失败：{last_exc}")
