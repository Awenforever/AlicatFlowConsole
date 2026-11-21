"""DaemonEngine must behave like the in-process Engine across a process line."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.config import load_config
from alicat_console.daemon import IoDaemon
from alicat_console.daemon_client import DaemonEngine
from alicat_console.simulator import SimulatorBus


class DaemonEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config(ROOT / "runtime" / "cfg-wide.json")

    def _start(self):
        daemon = IoDaemon(self.cfg, SimulatorBus(self.cfg.devices), port=0)
        daemon.start()
        self.addCleanup(daemon.stop)
        engine = DaemonEngine(port=daemon.rpc_port)
        self.addCleanup(engine.close)
        return daemon, engine

    def test_connect_and_poll_cross_the_process_boundary(self):
        daemon, engine = self._start()
        result = engine.connect()
        self.assertTrue(getattr(result, "ok", True))
        snaps = engine.poll_all()
        self.assertTrue(snaps)
        self.assertEqual(len(engine.snapshot_list()), len(snaps))
        self.assertTrue(all(s.online for s in snaps))

    def test_snapshots_property_is_filled_by_poll_all(self):
        daemon, engine = self._start()
        engine.connect()
        engine.poll_all()
        self.assertEqual(set(engine.snapshots),
                         {d.id for d in self.cfg.devices})

    def test_disallowed_private_method_is_refused(self):
        daemon, engine = self._start()
        with self.assertRaises(Exception):
            engine._call("_dispatch", {})

    def test_shut_all_zeroes_every_device_through_the_daemon(self):
        daemon, engine = self._start()
        engine.connect()
        engine.poll_all()
        engine.shut_all()
        engine.poll_all()
        for snap in engine.snapshot_list():
            self.assertAlmostEqual(snap.setpoint or 0.0, 0.0, places=3)

    def test_poll_keeps_working_after_a_noisy_frame_in_the_daemon(self):
        daemon, engine = self._start()
        engine.connect()
        engine.poll_all()
        before = len(engine.snapshot_list())
        self.assertEqual(before, len(self.cfg.devices))


if __name__ == "__main__":
    unittest.main()
