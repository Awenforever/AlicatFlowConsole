"""ModbusBus against an in-memory RTU slave."""
from __future__ import annotations

import unittest

from alicat_console.modbus import FloatPair, crc16
from alicat_console.modbus_bus import (ModbusBus, REG_CMD_ID, REG_FW_MAJOR,
                                       REG_READINGS, REG_SETPOINT, REG_STATUS)
from alicat_console.bus_select import make_bus, uses_modbus
from alicat_console.models import AppConfig, DeviceConfig, PortConfig


def with_crc(body: bytes) -> bytes:
    crc = crc16(body)
    return body + bytes((crc & 0xFF, (crc >> 8) & 0xFF))


def put_float(registers: dict[int, int], address: int, value: float) -> None:
    pair = FloatPair.from_value(value)
    registers[address] = pair.high
    registers[address + 1] = pair.low


class FakeTransport:
    def __init__(self, unit: int, registers: dict[int, int]):
        self.unit = unit
        self.registers = dict(registers)

    def close(self) -> None:
        pass

    def exchange(self, frame: bytes) -> bytes:
        unit, function = frame[0], frame[1]
        if unit != self.unit:
            raise AssertionError("wrong unit")
        if function == 0x03:
            address = int.from_bytes(frame[2:4], "big")
            count = int.from_bytes(frame[4:6], "big")
            data = b"".join(self.registers.get(address + i, 0).to_bytes(2, "big")
                            for i in range(count))
            return with_crc(bytes((unit, function, len(data))) + data)
        if function == 0x10:
            address = int.from_bytes(frame[2:4], "big")
            count = int.from_bytes(frame[4:6], "big")
            payload = frame[7:7 + count * 2]
            for i in range(count):
                self.registers[address + i] = int.from_bytes(
                    payload[i * 2:i * 2 + 2], "big")
            if address == REG_CMD_ID:
                self.registers[1005] = 0
                self.registers[1006] = 0
                self.registers[1007] = 0
                self.registers[1008] = 1
            return with_crc(bytes((unit, function)) + frame[2:4] + frame[4:6])
        return with_crc(bytes((unit, function | 0x80, 0x01)))


def slave_registers() -> dict[int, int]:
    registers: dict[int, int] = {}
    put_float(registers, REG_SETPOINT, 12.5)
    values = {0: 500.0, 1: 14.7, 2: 24.0, 3: 400.0}
    for index, value in values.items():
        put_float(registers, REG_READINGS + index * 2, value)
    types = {0: 5, 1: 2, 2: 3, 3: 4}          # mass, pressure, temperature, volumetric
    for index in range(20):
        registers[1399 + 12 * index] = types.get(index, 0)
    registers[REG_STATUS] = 0
    registers[REG_STATUS + 1] = 0
    registers[REG_FW_MAJOR] = 10
    registers[REG_FW_MAJOR + 1] = 5
    registers[REG_FW_MAJOR + 2] = 0
    registers[REG_FW_MAJOR + 3] = 0
    registers[1093] = 1
    registers[1094] = 1204
    return registers


class ModbusBusTests(unittest.TestCase):
    def setUp(self):
        self.device = DeviceConfig(id="d1", label="CH4", gas="CH4",
                                   port_id="p1", unit_id="A", unit="SCCM",
                                   full_scale=500.0)
        cfg = AppConfig(profile_name="t", ports=[PortConfig(id="p1", port="COM_TEST")],
                        devices=[self.device])
        self.transport = FakeTransport(1, slave_registers())
        self.bus = ModbusBus(cfg, transport_factory=lambda _port: self.transport)

    def test_default_slave_is_one_regardless_of_the_ascii_letter(self):
        self.assertEqual(ModbusBus.slave_address(self.device), 1)
        self.device.unit_id = "B"
        self.assertEqual(ModbusBus.slave_address(self.device), 1)
        self.device.unit_id = "E"
        self.assertEqual(ModbusBus.slave_address(self.device), 1)

    def test_explicit_slave_address_wins_over_the_letter(self):
        self.device.slave_address = 17
        self.assertEqual(ModbusBus.slave_address(self.device), 17)

    def test_poll_maps_readings_to_the_frame_order(self):
        frame = self.bus.poll_device(self.device)
        self.assertAlmostEqual(frame.numeric[0], 14.7, places=3)
        self.assertAlmostEqual(frame.numeric[1], 24.0, places=3)
        self.assertAlmostEqual(frame.numeric[2], 400.0, places=3)
        self.assertAlmostEqual(frame.numeric[3], 500.0, places=3)
        self.assertAlmostEqual(frame.numeric[4], 12.5, places=3)
        self.assertEqual(frame.gas, "CH4")

    def test_set_setpoint_writes_the_float_pair(self):
        self.bus.set_setpoint(self.device, 3.5)
        self.assertEqual(FloatPair(self.transport.registers[REG_SETPOINT],
                                   self.transport.registers[REG_SETPOINT + 1]).value(),
                         3.5)

    def test_hold_sends_command_six_with_argument_one(self):
        self.bus.hold_closed(self.device)
        self.assertEqual((self.transport.registers[REG_CMD_ID] << 16)
                         | self.transport.registers[REG_CMD_ID + 1], 6)
        argument = ((self.transport.registers[1003] << 16)
                    | self.transport.registers[1004])
        self.assertEqual(argument, 1)

    def test_set_units_uses_the_reading_offset_and_code(self):
        self.bus.set_units(self.device, "SCCM")
        command_id = ((self.transport.registers[1001] << 16)
                      | self.transport.registers[1002])
        argument = ((self.transport.registers[1003] << 16)
                    | self.transport.registers[1004])
        self.assertEqual(command_id, 65300 + 7)   # mass flow reading
        self.assertEqual(argument, 12)            # Appendix B: SCCM

    def test_unknown_unit_is_rejected(self):
        with self.assertRaises(Exception):
            self.bus.set_units(self.device, "BANANAS")

    def test_read_only_refuses_writes(self):
        self.bus.set_read_only(True)
        with self.assertRaises(Exception):
            self.bus.set_setpoint(self.device, 3.5)

    def test_read_info_reports_firmware_and_serial(self):
        info = self.bus.read_info(self.device)
        self.assertEqual(info["firmware"], "10v05")
        self.assertEqual(info["serial"], "66740")


class PortProtocolPersistenceTests(unittest.TestCase):
    def test_protocol_survives_a_round_trip(self):
        import tempfile
        from pathlib import Path
        from alicat_console.config import load_config, save_config

        cfg = AppConfig(profile_name="t",
                        ports=[PortConfig(id="p1", port="COM_TEST",
                                          protocol="modbus")],
                        devices=[])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cfg.json"
            save_config(cfg, path)
            loaded = load_config(path)
        self.assertEqual(loaded.ports[0].protocol, "modbus")


class ModbusScanTests(unittest.TestCase):
    def test_scan_reports_only_answering_slaves(self):
        device = DeviceConfig(id="d1", label="CH4", gas="CH4",
                              port_id="p1", unit_id="A")
        cfg = AppConfig(profile_name="t",
                        ports=[PortConfig(id="p1", port="COM_TEST",
                                          protocol="modbus")],
                        devices=[device])
        transport = FakeTransport(1, slave_registers())
        bus = ModbusBus(cfg, transport_factory=lambda _port: transport)
        found = bus.scan()
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["unit_id"], "A")
        self.assertEqual(found[0]["port_id"], "p1")


class BusSelectionTests(unittest.TestCase):
    def _cfg(self, protocol: str) -> AppConfig:
        return AppConfig(profile_name="t",
                         ports=[PortConfig(id="p1", port="COM_TEST",
                                           protocol=protocol)],
                         devices=[DeviceConfig(id="d1", label="d", gas="CH4",
                                               port_id="p1", unit_id="A")])

    def test_all_modbus_ports_select_the_modbus_bus(self):
        cfg = self._cfg("modbus")
        self.assertTrue(uses_modbus(cfg))
        self.assertEqual(type(make_bus(cfg)).__name__, "ModbusBus")

    def test_ascii_ports_keep_the_ascii_bus(self):
        cfg = self._cfg("ascii")
        self.assertFalse(uses_modbus(cfg))
        self.assertEqual(type(make_bus(cfg)).__name__, "AlicatBus")


if __name__ == "__main__":
    unittest.main()
