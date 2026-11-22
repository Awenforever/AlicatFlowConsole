"""The loopback control port: whitelist, caps, and read-only refusal."""
import json
import os
import socket
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.control_port import ControlServer


class StubWindow:
    def __init__(self, cfg):
        self.cfg = cfg
        self.read_only = True
        self.connected = True
        self._last_snapshots = {}
        self.steps = []
        self.log = []

    def _append_log(self, level, message):
        self.log.append((level, message))

    def _run_control_step(self, device_id, value, hold_s):
        self.steps.append((device_id, value, hold_s))


class ControlPortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cfg = load_config(ROOT / "config.rig.json")
        cls.window = StubWindow(cfg)
        # A fixed port collides with whatever else the machine runs
        # (DSH itself holds 18765 on invictus); let the OS pick a free one.
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            cls.port = probe.getsockname()[1]
        cls.server = ControlServer(cls.window, cls.port)

    @classmethod
    def tearDownClass(cls):
        cls.server.server.close()

    def ask(self, payload):
        # QTcpServer needs the Qt event loop; a blocking recv would just time
        # out, so the socket is non-blocking and the loop is pumped by hand.
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=3)
        sock.setblocking(False)
        sock.sendall((json.dumps(payload) + "\n").encode())
        data = b""
        deadline = time.time() + 4
        while time.time() < deadline and not data.endswith(b"\n"):
            self.app.processEvents()
            try:
                chunk = sock.recv(65536)
            except BlockingIOError:
                time.sleep(0.01)
                continue
            if not chunk:
                break
            data += chunk
        sock.close()
        self.assertTrue(data.endswith(b"\n"), f"no reply within 4 s: {data!r}")
        return json.loads(data.decode())

    def test_state_lists_every_device(self):
        reply = self.ask({"cmd": "state"})
        self.assertTrue(reply["ok"])
        self.assertEqual(len(reply["devices"]), len(self.window.cfg.devices))

    def test_read_only_refuses_writes(self):
        self.window.read_only = True
        self.window.steps.clear()
        reply = self.ask({"cmd": "set", "device": "SN565229", "value": 0.5})
        self.assertFalse(reply["ok"])
        self.assertIn("read-only", reply["error"])
        self.assertEqual(self.window.steps, [])

    def test_cap_rejects_large_steps(self):
        self.window.read_only = False
        self.window.steps.clear()
        reply = self.ask({"cmd": "set", "device": "SN565229", "value": 100.0})
        self.assertFalse(reply["ok"])
        self.assertIn("full scale", reply["error"])
        self.assertEqual(self.window.steps, [])

    def test_small_step_is_forwarded_with_hold(self):
        self.window.read_only = False
        self.window.steps.clear()
        reply = self.ask({"cmd": "set", "device": "SN565229", "value": 1.0,
                          "hold_s": 8})
        self.assertTrue(reply["ok"])
        self.assertEqual(self.window.steps[-1][0], "SN565229")
        self.assertAlmostEqual(self.window.steps[-1][1], 1.0)
        self.assertAlmostEqual(self.window.steps[-1][2], 8.0)

    def test_unknown_device_is_refused(self):
        self.window.read_only = False
        reply = self.ask({"cmd": "set", "device": "nope", "value": 0.1})
        self.assertFalse(reply["ok"])


if __name__ == "__main__":
    unittest.main()
