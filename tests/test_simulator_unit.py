"""The simulator must report the unit the device is configured with."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))


class SimulatedUnit(unittest.TestCase):
    def _device(self, unit):
        from alicat_console.models import DeviceConfig

        return DeviceConfig(id="d", port_id="p", label="L", unit_id="A",
                            gas="N2", unit=unit, full_scale=100.0)

    def test_configured_unit_is_reported(self):
        from alicat_console.simulator import FakeDevice

        for unit in ("SLPM", "SCCM", "NLPM"):
            fake = FakeDevice(self._device(unit))
            self.assertEqual(fake.unit_label, unit,
                             "a simulated device must report its own unit")

    def test_unset_unit_still_reports_a_default(self):
        from alicat_console.simulator import FakeDevice

        fake = FakeDevice(self._device(""))
        self.assertEqual(fake.unit_label, "SCCM")


if __name__ == "__main__":
    unittest.main()