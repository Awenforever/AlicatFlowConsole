
"""Round-22 behaviour: particle bursts, gas/unit adoption, log row visibility."""
from __future__ import annotations

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig, MappingConfig  # noqa: E402


def _device(**kwargs) -> DeviceConfig:
    base = dict(
        id="dev", label="CH4 主流量", gas="CH4", port_id="bus1", unit_id="A",
        unit="SCCM", role="fuel", full_scale=500.0, max_setpoint=500.0,
        decimals=4,
    )
    base.update(kwargs)
    return DeviceConfig(**base)


class ParticleBurstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_grains_are_released_in_bursts_of_one_to_three(self):
        from alicat_console.ui.main_window import FlowGauge

        gauge = FlowGauge()
        gauge.actual = 100.0
        gauge.setpoint = 100.0
        gauge.full_scale = 500.0
        gauge.perfect = True
        gauge._timer.stop()          # drive the tick by hand
        bursts = []
        previous = 0
        for _ in range(240):         # 240 * 40 ms = 9.6 s of animation
            gauge._advance_particles()
            delta = len(gauge._particles) - previous
            if delta > 0:
                bursts.append(delta)
            previous = len(gauge._particles)
        self.assertGreaterEqual(len(bursts), 5,
                                "the stream should keep emitting")
        self.assertTrue(all(1 <= size <= 3 for size in bursts),
                        f"burst sizes out of range: {bursts}")
        self.assertTrue(any(size > 1 for size in bursts),
                        "particles must not arrive strictly one at a time")
        gauge.deleteLater()

    def test_no_particles_when_nothing_flows(self):
        from alicat_console.ui.main_window import FlowGauge

        gauge = FlowGauge()
        gauge.actual = 0.0
        gauge.perfect = True
        for _ in range(100):
            gauge._advance_particles()
        self.assertEqual(gauge._particles, [])
        gauge.deleteLater()


class DeclaredGasUnitTests(unittest.TestCase):
    def _host(self, mapping: MappingConfig | None, conditions=()):
        host = types.SimpleNamespace()
        host._mappings = {mapping.device_id: mapping} if mapping else {}
        host._last_snapshots = {}
        host.conditions = list(conditions)
        return host

    def test_header_gas_and_unit_are_written_to_the_device(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="CH4", unit="SCCM")
        mapping = MappingConfig(device_id="dev", column="E", header="old")
        host = self._host(mapping)
        notes = MainWindow._declared_from_header(
            host, device, "C2H4 (SLPM)", column="E"
        )
        self.assertEqual(device.gas, "C2H4")
        self.assertEqual(device.unit, "SLPM")
        self.assertAlmostEqual(mapping.scale, 1.0)
        joined = "；".join(notes)
        self.assertIn("C2H4", joined)
        self.assertIn("SLPM", joined)

    def test_a_generic_header_falls_back_to_the_column_text(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="N2", unit="SCCM")
        mapping = MappingConfig(device_id="dev", column="F", header="气体")
        hosts = self._host(mapping)
        hosts.conditions = [
            types.SimpleNamespace(source_values={"F": "CH4"}),
            types.SimpleNamespace(source_values={"F": "CH4"}),
        ]
        MainWindow._declared_from_header(hosts, device, "气体", column="F")
        self.assertEqual(device.gas, "CH4")

    def test_a_blank_column_leaves_the_device_definition_alone(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="N2", unit="SCCM")
        mapping = MappingConfig(device_id="dev", column="G", header="流量")
        host = self._host(mapping)
        host.conditions = [types.SimpleNamespace(source_values={"G": "12.5"})]
        MainWindow._declared_from_header(host, device, "流量", column="G")
        self.assertEqual(device.gas, "N2")
        self.assertEqual(device.unit, "SCCM")


class LogRowVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_a_row_logged_before_the_panel_is_shown_still_renders(self):
        from alicat_console.ui.log_panel import LogPanel

        panel = LogPanel()
        panel.append("INFO", "启动前写入的一行", "10:00:00")
        panel.show()
        self.app.processEvents()
        self.assertEqual(len(panel._row_widgets), 1)
        self.assertTrue(panel._row_widgets[0].isVisible())
        panel.close()
        panel.deleteLater()


if __name__ == "__main__":
    unittest.main()
