"""One conversion only: the mapping scale carries the unit change."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.excel_loader import _declared_to_device  # noqa: E402
from alicat_console.models import DeviceConfig, MappingConfig  # noqa: E402


class DeclaredUnitTests(unittest.TestCase):
    def _device(self, unit="SCCM"):
        return DeviceConfig(id="n2", unit_id="C", label="N2", gas="N2",
                            port_id="bus1", unit=unit, full_scale=250.0,
                            max_setpoint=250.0)

    def test_the_scale_is_the_only_conversion(self):
        # 0.201945 slpm on a 250 sccm device: scale 1000 turns it into 201.945.
        mapping = MappingConfig(device_id="n2", column="J", header="稀释剂 (slpm)",
                                unit="SLPM", scale=1000.0)
        raw = 0.2019451572
        target = _declared_to_device(raw * mapping.scale, mapping, self._device())
        self.assertAlmostEqual(target, 201.9451572, places=6)

    def test_a_declaration_that_cannot_be_converted_is_refused(self):
        mapping = MappingConfig(device_id="n2", column="J", header="压力",
                                unit="PSIA", scale=1.0)
        with self.assertRaises(ValueError):
            _declared_to_device(1.0, mapping, self._device())

    def test_the_same_unit_is_a_pass_through(self):
        mapping = MappingConfig(device_id="n2", column="J", header="x",
                                unit="SCCM", scale=1.0)
        self.assertEqual(_declared_to_device(5.0, mapping, self._device()), 5.0)


if __name__ == "__main__":
    unittest.main()
