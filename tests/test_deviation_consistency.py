"""One deviation definition for the cards and the diagnostics window."""
import os, sys, unittest

ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig, DeviceSnapshot
from alicat_console.ui.view_state import deviation_pct


class DeviationConsistency(unittest.TestCase):
    def setUp(self):
        self.device = DeviceConfig(id="d1", port_id="bus_main", label="A",
                                   unit_id="A", gas="CH4", unit="SCCM",
                                   full_scale=500.0)

    def test_zero_setpoint_uses_full_scale(self):
        snap = DeviceSnapshot(device_id="d1", unit_id="A", mass_flow=100.0,
                              setpoint=0.0, online=True)
        self.assertAlmostEqual(deviation_pct(self.device, snap), 20.0)

    def test_nonzero_setpoint_is_relative(self):
        snap = DeviceSnapshot(device_id="d1", unit_id="A", mass_flow=110.0,
                              setpoint=100.0, online=True)
        self.assertAlmostEqual(deviation_pct(self.device, snap), 10.0)

    def test_missing_values_are_none(self):
        self.assertIsNone(deviation_pct(self.device, None))
        snap = DeviceSnapshot(device_id="d1", unit_id="A", setpoint=None,
                              mass_flow=None, online=True)
        self.assertIsNone(deviation_pct(self.device, snap))

    def test_diagnostics_row_matches_the_card(self):
        from PySide6.QtWidgets import QApplication

        QApplication.instance() or QApplication([])
        from alicat_console.ui.compact_diagnostics import DiagnosticsDialog

        from alicat_console.config import load_config

        dialog = DiagnosticsDialog.__new__(DiagnosticsDialog)
        dialog.cfg = load_config(None)
        snap = DeviceSnapshot(device_id="d1", unit_id="A", gas="CH4",
                              mass_flow=100.0, setpoint=0.0, online=True)
        values, _label = dialog._device_row(self.device, snap)
        self.assertEqual(values[6], "20.00")


if __name__ == "__main__":
    unittest.main()
