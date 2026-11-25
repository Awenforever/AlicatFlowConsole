"""Gas register is chosen by firmware, not typed by hand."""
from __future__ import annotations

import unittest

from alicat_console.models import (AppConfig, DeviceConfig, PortConfig,
                                   gas_register_for_firmware)


class GasRegisterTests(unittest.TestCase):
    def test_gp07_firmware_uses_register_46(self):
        self.assertEqual(gas_register_for_firmware("GP07R100"), 46)
        self.assertEqual(gas_register_for_firmware("gp07"), 46)

    def test_newer_firmware_uses_register_125(self):
        self.assertEqual(gas_register_for_firmware("10v23.0-R24"), 125)
        self.assertEqual(gas_register_for_firmware("6v17.0"), 125)

    def test_blank_firmware_falls_back_to_125(self):
        self.assertEqual(gas_register_for_firmware(""), 125)

    def test_engine_fills_the_register_from_the_identity_read(self):
        from alicat_console.engine import Engine

        device = DeviceConfig(id="d1", label="He", gas="He", port_id="p1",
                              unit_id="A")
        cfg = AppConfig(profile_name="t", ports=[PortConfig(id="p1")],
                        devices=[device])

        class StubBus:
            def read_info(self, dev):
                return {"firmware": "GP07R100", "supported": {}, "errors": {}}

        engine = Engine(cfg, StubBus())
        engine._read_info(device, [])
        self.assertEqual(device.gas_register, 46)

    def test_explicit_register_is_not_overwritten(self):
        from alicat_console.engine import Engine

        device = DeviceConfig(id="d1", label="He", gas="He", port_id="p1",
                              unit_id="A", gas_register=125)
        cfg = AppConfig(profile_name="t", ports=[PortConfig(id="p1")],
                        devices=[device])

        class StubBus:
            def read_info(self, dev):
                return {"firmware": "GP07R100", "supported": {}, "errors": {}}

        engine = Engine(cfg, StubBus())
        engine._read_info(device, [])
        self.assertEqual(device.gas_register, 125)


if __name__ == "__main__":
    unittest.main()
