"""The daemon keeps a bounded, per-device history for fast reads."""
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceSnapshot
from alicat_console.stream_buffer import StreamBuffer


def snap(flow):
    return DeviceSnapshot(device_id="d1", unit_id="A", online=True,
                          mass_flow=flow, setpoint=0.0, pressure=14.8,
                          temperature=22.0)


class StreamBufferTests(unittest.TestCase):
    def test_window_drops_old_samples(self):
        buf = StreamBuffer(window_s=1.0)
        now = [1000.0]
        for i in range(30):
            now[0] += 0.1
            buf.append("d1", snap(float(i)), clock=lambda: now[0])
        tail = buf.tail("d1")
        self.assertLessEqual(len(tail), 12)
        self.assertEqual(tail[-1].mass_flow, 29.0)

    def test_maxlen_caps_memory(self):
        buf = StreamBuffer(window_s=10_000.0, max_per_device=50)
        for i in range(500):
            buf.append("d1", snap(float(i)))
        self.assertEqual(len(buf.tail("d1")), 50)

    def test_seconds_filter(self):
        buf = StreamBuffer(window_s=60.0)
        now = [0.0]
        for i in range(10):
            now[0] += 1.0
            buf.append("d1", snap(float(i)), clock=lambda: now[0])
        self.assertLessEqual(len(buf.tail("d1", seconds=2.0)), 3)

    def test_unknown_device_is_empty(self):
        self.assertEqual(StreamBuffer().tail("nope"), [])


class DaemonStreamTests(unittest.TestCase):
    def test_daemon_serves_the_tail(self):
        from alicat_console.config import load_config
        from alicat_console.daemon import IoDaemon
        from alicat_console.daemon_client import DaemonEngine
        from alicat_console.simulator import SimulatorBus

        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        daemon = IoDaemon(cfg, SimulatorBus(cfg.devices), port=0)
        daemon.start()
        self.addCleanup(daemon.stop)
        engine = DaemonEngine(port=daemon.rpc_port)
        self.addCleanup(engine.close)
        engine.connect()
        engine.poll_all()
        deadline = time.time() + 3.0
        while time.time() < deadline and not daemon.stream.devices():
            time.sleep(0.05)
        device_id = cfg.devices[0].id
        samples = engine.tail(device_id, 60.0)
        self.assertTrue(samples)


if __name__ == "__main__":
    unittest.main()
