
"""Engine-level proof that a unit change really reaches the device."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.config import default_config  # noqa: E402
from alicat_console.engine import Engine  # noqa: E402
from alicat_console.protocol import build_default_unit  # noqa: E402
from alicat_console.simulator import SimulatorBus  # noqa: E402


class UnitSelectCommandTests(unittest.TestCase):
    def test_the_wire_format_is_fps(self):
        self.assertEqual(build_default_unit("a", 5, 7), "A FPS 1 0 0 5 7")

    def test_an_unknown_unit_has_no_fps_code(self):
        from alicat_console.units import fps_target

        with self.assertRaises(ValueError):
            fps_target("BANANAS")


class EngineUnitChangeTests(unittest.TestCase):
    def _engine(self, read_only: bool = False):
        cfg = default_config()
        bus = SimulatorBus(cfg.devices, latency_s=0.0, read_only=read_only)
        engine = Engine(cfg, bus, read_only=read_only)
        conn = engine.connect()
        self.assertTrue(conn.connected, conn.message)
        dev = next(d for d in cfg.devices if d.id == "ch4_main")
        return cfg, engine, dev

    def test_a_device_unit_write_is_refused_by_design(self):
        # Operator decision: the instrument keeps its factory unit and the
        # software converts, so a differing unit must not touch the device.
        cfg, engine, dev = self._engine()
        before = engine.snapshots["ch4_main"].unit_label
        ok, message = engine.change_units("ch4_main", "SLPM")
        self.assertFalse(ok)
        self.assertIn("换算", message)
        self.assertEqual(engine.snapshots["ch4_main"].unit_label, before)

    def test_matching_unit_is_adopted_without_a_write(self):
        cfg, engine, dev = self._engine()
        current = engine.snapshots["ch4_main"].unit_label
        ok, message = engine.change_units("ch4_main", current)
        self.assertTrue(ok, message)
        dev = next(d for d in cfg.devices if d.id == "ch4_main")
        self.assertEqual(dev.unit.upper(), current.upper())

    def test_read_only_mode_refuses(self):
        cfg, engine, dev = self._engine(read_only=True)
        ok, message = engine.change_units("ch4_main", "SLPM")
        self.assertFalse(ok)
        self.assertIn("只读", message)


if __name__ == "__main__":
    unittest.main()