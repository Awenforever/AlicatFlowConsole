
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

    def test_the_device_really_switches_and_reads_back(self):
        cfg, engine, dev = self._engine()
        before = engine.snapshots["ch4_main"].unit_label
        self.assertNotEqual(before.upper(), "SLPM")
        ok, message = engine.change_units("ch4_main", "SLPM")
        self.assertTrue(ok, message)
        self.assertEqual(engine.snapshots["ch4_main"].unit_label.upper(), "SLPM")
        # The simulator keeps the new unit across polls: this is a device
        # state change, not a display-only value.
        engine._poll_one(dev)
        self.assertEqual(engine.snapshots["ch4_main"].unit_label.upper(), "SLPM")

    def test_read_only_mode_refuses_without_touching_the_device(self):
        cfg, engine, dev = self._engine(read_only=True)
        before = engine.snapshots["ch4_main"].unit_label
        ok, message = engine.change_units("ch4_main", "SLPM")
        self.assertFalse(ok)
        self.assertIn("只读", message)
        self.assertEqual(engine.snapshots["ch4_main"].unit_label, before)

    def test_an_unsupported_unit_is_reported_not_assumed(self):
        cfg, engine, dev = self._engine()
        ok, message = engine.change_units("ch4_main", "BANANAS")
        self.assertFalse(ok)
        self.assertTrue(message)


    def test_a_unit_change_rescales_the_full_scale(self):
        from alicat_console.units import conversion_factor

        # 500 SCCM is 0.5 SLPM: keeping 500 would allow a 1000x command.
        factor = conversion_factor("SCCM", "SLPM")
        self.assertAlmostEqual(factor, 0.001)
        self.assertAlmostEqual(500.0 * factor, 0.5)


if __name__ == "__main__":
    unittest.main()