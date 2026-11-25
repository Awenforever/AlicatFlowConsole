"""Write guard and declared-unit conversion."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.bus import AlicatBus
from alicat_console.errors import TransportError
from alicat_console.models import AppConfig, DeviceConfig, MappingConfig, PortConfig
from alicat_console.units import convert_flow, parse_declared_unit


def make_device(**kw):
    base = dict(id="d", label="D", gas="CH4", port_id="p", unit_id="B",
                unit="SCCM", full_scale=500.0, max_setpoint=500.0, decimals=2)
    base.update(kw)
    return DeviceConfig(**base)


class WriteGuardTests(unittest.TestCase):
    def setUp(self):
        self.bus = AlicatBus(AppConfig(ports=[PortConfig(id="p", port="COM1")],
                                       devices=[]), read_only=False)

    def test_inside_range_is_allowed(self):
        device = make_device()
        self.bus._guard_setpoint(device, 25.0)
        self.bus._guard_setpoint(device, 500.0)

    def test_above_full_scale_is_refused(self):
        device = make_device()
        with self.assertRaises(TransportError) as ctx:
            self.bus._guard_setpoint(device, 500.01)
        self.assertIn("超出", str(ctx.exception))

    def test_negative_is_refused(self):
        with self.assertRaises(TransportError):
            self.bus._guard_setpoint(make_device(), -1.0)

    def test_unknown_range_is_refused(self):
        with self.assertRaises(TransportError):
            self.bus._guard_setpoint(make_device(full_scale=0.0, max_setpoint=0.0), 1.0)

    def test_max_setpoint_below_full_scale_wins(self):
        device = make_device(max_setpoint=200.0)
        with self.assertRaises(TransportError):
            self.bus._guard_setpoint(device, 300.0)


class DeclaredUnitTests(unittest.TestCase):
    def test_header_units(self):
        self.assertEqual(parse_declared_unit("CH4 流量 (SLPM)"), "SLPM")
        self.assertEqual(parse_declared_unit("质量流量 sccm"), "SCCM")
        self.assertEqual(parse_declared_unit("流量"), "")

    def test_conversion(self):
        self.assertAlmostEqual(convert_flow(500, "SCCM", "SLPM"), 0.5)
        self.assertAlmostEqual(convert_flow(1, "SLPM", "SCCM"), 1000.0)
        self.assertIsNone(convert_flow(1, "SCCM", "PSIA"))

    def test_target_conversion_happens_once_at_binding(self):
        from alicat_console.excel_loader import _declared_to_device
        from alicat_console.units import conversion_factor

        device = make_device(unit="SCCM")
        mapping = MappingConfig(device_id="d", column="B", header="(SLPM)",
                                unit="SLPM")
        # Binding puts the declared-to-device factor into the mapping scale;
        # the loader must not convert the already-scaled value a second time.
        mapping.scale = conversion_factor("SLPM", "SCCM")
        self.assertAlmostEqual(_declared_to_device(0.5 * mapping.scale,
                                                   mapping, device), 500.0)

    def test_target_conversion_is_identity_without_unit(self):
        from alicat_console.excel_loader import _declared_to_device

        device = make_device(unit="SCCM")
        mapping = MappingConfig(device_id="d", column="B", header="流量", unit="")
        self.assertAlmostEqual(_declared_to_device(123.0, mapping, device), 123.0)


if __name__ == "__main__":
    unittest.main()
