"""Modbus RTU framing and register helpers.

Pure protocol layer: no serial port, no Qt.  The bus that drives the real
instrument builds on these functions, and tests exercise them against an
in-memory slave.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

READ_HOLDING = 0x03
WRITE_SINGLE = 0x06
WRITE_MULTIPLE = 0x10

EXCEPTION_TEXT = {
    1: "非法功能码",
    2: "非法寄存器地址",
    3: "非法数据值",
    4: "从站设备故障",
    6: "从站忙",
}


class ModbusError(Exception):
    """A protocol-level failure (bad CRC, exception reply, short frame)."""

    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def _append_crc(body: bytes) -> bytes:
    crc = crc16(body)
    return body + bytes((crc & 0xFF, (crc >> 8) & 0xFF))


def build_read(unit: int, address: int, count: int) -> bytes:
    """FC03: read `count` holding registers starting at `address`."""
    if not 1 <= count <= 125:
        raise ModbusError("寄存器数量超出范围：" + str(count))
    body = struct.pack(">BBHH", unit & 0xFF, READ_HOLDING,
                       address & 0xFFFF, count & 0xFFFF)
    return _append_crc(body)


def build_write(unit: int, address: int, value: int) -> bytes:
    """FC06: write one holding register."""
    body = struct.pack(">BBHH", unit & 0xFF, WRITE_SINGLE,
                       address & 0xFFFF, value & 0xFFFF)
    return _append_crc(body)


def build_write_multiple(unit: int, address: int, values: list[int]) -> bytes:
    """FC16: write consecutive holding registers."""
    if not 1 <= len(values) <= 123:
        raise ModbusError("寄存器数量超出范围：" + str(len(values)))
    data = b"".join(int(value).to_bytes(2, "big") for value in values)
    body = struct.pack(">BBHHB", unit & 0xFF, WRITE_MULTIPLE,
                       address & 0xFFFF, len(values), len(data)) + data
    return _append_crc(body)


def parse_write_multiple(frame: bytes, unit: int, address: int,
                         count: int) -> None:
    """FC16 replies carry the start address and the register count."""
    check_crc(frame)
    if len(frame) != 8:
        raise ModbusError("多寄存器写应答长度异常：" + frame.hex())
    if frame[0] != unit or frame[1] != WRITE_MULTIPLE:
        raise ModbusError("多寄存器写应答头不符：" + frame.hex())
    echoed_address = int.from_bytes(frame[2:4], "big")
    echoed_count = int.from_bytes(frame[4:6], "big")
    if echoed_address != address & 0xFFFF or echoed_count != count:
        raise ModbusError("多寄存器写应答不符：" + str(echoed_address) + "/" + str(echoed_count))


def check_crc(frame: bytes) -> None:
    if len(frame) < 4:
        raise ModbusError("帧过短：" + frame.hex())
    body, crc = frame[:-2], frame[-2] | (frame[-1] << 8)
    if crc16(body) != crc:
        raise ModbusError("CRC 校验失败：" + frame.hex())


def parse_read(frame: bytes, unit: int, count: int) -> list[int]:
    """Validate an FC03 reply and return its registers."""
    check_crc(frame)
    if len(frame) < 5:
        raise ModbusError("应答过短：" + frame.hex())
    if frame[0] != unit:
        raise ModbusError("从站地址不符：" + str(frame[0]) + " != " + str(unit))
    if frame[1] & 0x80:
        code = frame[2]
        raise ModbusError("设备异常应答：" + EXCEPTION_TEXT.get(code, "未知代码 " + str(code)), code)
    if frame[1] != READ_HOLDING:
        raise ModbusError("功能码不符：" + str(frame[1]))
    byte_count = frame[2]
    data = frame[3:-2]
    if byte_count != len(data) or byte_count != 2 * count:
        raise ModbusError("字节数不符：" + str(byte_count) + "/" + str(len(data)) + "/" + str(2 * count))
    return [int.from_bytes(data[i:i + 2], "big") for i in range(0, len(data), 2)]


def parse_write(frame: bytes, unit: int, address: int, value: int) -> None:
    """FC06 replies echo the request; anything else is a failure."""
    check_crc(frame)
    if len(frame) != 8:
        raise ModbusError("写应答长度异常：" + frame.hex())
    if frame[0] != unit or frame[1] != WRITE_SINGLE:
        raise ModbusError("写应答头不符：" + frame.hex())
    echoed_address = int.from_bytes(frame[2:4], "big")
    echoed_value = int.from_bytes(frame[4:6], "big")
    if echoed_address != address & 0xFFFF or echoed_value != value & 0xFFFF:
        raise ModbusError("写应答回显不符：" + str(echoed_address) + "/" + str(echoed_value))


@dataclass
class FloatPair:
    """Two registers holding one IEEE-754 single, big-endian (ABCD)."""
    high: int
    low: int

    @classmethod
    def from_value(cls, value: float) -> "FloatPair":
        high, low = struct.unpack(">HH", struct.pack(">f", float(value)))
        return cls(high, low)

    def value(self) -> float:
        return struct.unpack(">f", struct.pack(">HH", self.high, self.low))[0]

    def registers(self) -> tuple[int, int]:
        return self.high, self.low

    def registers_to_bytes(self) -> bytes:
        return struct.pack(">HH", self.high, self.low)


def registers_to_float(registers: list[int], index: int) -> float:
    return FloatPair(registers[index], registers[index + 1]).value()
