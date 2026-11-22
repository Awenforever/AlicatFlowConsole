"""Modbus RTU framing, against an in-memory slave."""
from __future__ import annotations

import unittest

from alicat_console.modbus import (
    FloatPair, ModbusError, build_read, build_write, build_write_multiple, check_crc, crc16,
    parse_read, parse_write, parse_write_multiple, registers_to_float,
)


def with_crc(body: bytes) -> bytes:
    crc = crc16(body)
    return body + bytes((crc & 0xFF, (crc >> 8) & 0xFF))


class FramingTests(unittest.TestCase):
    def test_read_request_matches_the_reference_vector(self):
        # 01 03 0000 000A C5CD is the example in the Modbus spec.
        self.assertEqual(build_read(1, 0, 10).hex(), "01030000000ac5cd")

    def test_write_request_round_trips_through_the_crc(self):
        frame = build_write(1, 0x03E8, 0x1388)
        self.assertEqual(len(frame), 8)
        check_crc(frame)

    def test_bad_crc_is_rejected(self):
        frame = bytearray(build_read(1, 0, 2)); frame[-1] ^= 0xFF
        with self.assertRaises(ModbusError):
            check_crc(bytes(frame))


class ResponseTests(unittest.TestCase):
    def test_read_reply_decodes_two_floats(self):
        payload = (b"\x01\x03\x08"
                   + FloatPair.from_value(12.5).registers_to_bytes()
                   + FloatPair.from_value(-3.25).registers_to_bytes())
        registers = parse_read(with_crc(payload), unit=1, count=4)
        self.assertAlmostEqual(registers_to_float(registers, 0), 12.5)
        self.assertAlmostEqual(registers_to_float(registers, 2), -3.25)

    def test_exception_reply_carries_the_code(self):
        frame = with_crc(bytes((0x01, 0x83, 0x02)))
        with self.assertRaises(ModbusError) as caught:
            parse_read(frame, unit=1, count=2)
        self.assertEqual(caught.exception.code, 2)

    def test_short_reply_is_rejected(self):
        with self.assertRaises(ModbusError):
            parse_read(with_crc(bytes((0x01, 0x03, 0x04, 0x00))), 1, 2)

    def test_write_multiple_reply_must_echo(self):
        frame = with_crc(bytes((0x01, 0x10, 0x03, 0xE8, 0x00, 0x02)))
        parse_write_multiple(frame, 1, 0x03E8, 2)
        bad = with_crc(bytes((0x01, 0x10, 0x03, 0xE8, 0x00, 0x01)))
        with self.assertRaises(ModbusError):
            parse_write_multiple(bad, 1, 0x03E8, 2)

    def test_write_multiple_builds_a_float_pair(self):
        high, low = FloatPair.from_value(12.5).registers()
        frame = build_write_multiple(1, 0x03F1, [high, low])
        self.assertEqual(frame[1], 0x10)
        self.assertEqual(frame[6], 4)
        check_crc(frame)

    def test_write_reply_must_echo(self):
        frame = with_crc(bytes((0x01, 0x06, 0x03, 0xE8, 0x13, 0x88)))
        parse_write(frame, 1, 0x03E8, 0x1388)
        other = with_crc(bytes((0x01, 0x06, 0x03, 0xE8, 0x00, 0x00)))
        with self.assertRaises(ModbusError):
            parse_write(other, 1, 0x03E8, 0x1388)


class FloatPairTests(unittest.TestCase):
    def test_round_trip_values(self):
        for value in (0.0, 12.5, -3.25, 500.0):
            self.assertAlmostEqual(FloatPair.from_value(value).value(), value, places=5)


class FakeSlave:
    """Tiny FC03/FC06 slave: enough for bus-level tests."""

    def __init__(self, unit: int, registers: dict[int, int]):
        self.unit = unit
        self.registers = dict(registers)

    def exchange(self, request: bytes) -> bytes:
        check_crc(request)
        unit, function = request[0], request[1]
        if unit != self.unit:
            raise ModbusError("wrong unit")
        if function == 0x03:
            address = int.from_bytes(request[2:4], "big")
            count = int.from_bytes(request[4:6], "big")
            values = [self.registers.get(address + i, 0) for i in range(count)]
            data = b"".join(v.to_bytes(2, "big") for v in values)
            return with_crc(bytes((unit, function, len(data))) + data)
        if function == 0x06:
            address = int.from_bytes(request[2:4], "big")
            value = int.from_bytes(request[4:6], "big")
            self.registers[address] = value
            return with_crc(request[:6])
        return with_crc(bytes((unit, function | 0x80, 0x01)))


class SlaveRoundTripTests(unittest.TestCase):
    def test_read_then_write(self):
        slave = FakeSlave(1, {1009: 0x4148, 1010: 0x0000})
        reply = slave.exchange(build_read(1, 1009, 2))
        registers = parse_read(reply, 1, 2)
        self.assertAlmostEqual(registers_to_float(registers, 0), 12.5)
        slave.exchange(build_write(1, 1009, 0x0000))
        self.assertEqual(slave.registers[1009], 0)


if __name__ == "__main__":
    unittest.main()
