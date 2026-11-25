"""A frozen window must end in a safe rig, not a silent one."""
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

from alicat_console.config import load_config
from alicat_console.daemon import IoDaemon


class SpyBus:
    """Simulator that counts the safety writes the daemon issues."""

    def __init__(self, devices):
        from alicat_console.simulator import SimulatorBus

        self.inner = SimulatorBus(devices)
        self.shut: list[str] = []
        self.held: list[str] = []
        self.setpoints: list[tuple[str, float]] = []

    def connect(self):
        self.inner.connect()

    def poll_device(self, device):
        return self.inner.poll_device(device)

    def set_setpoint(self, device, value):
        self.setpoints.append((device.id, value))
        return self.inner.set_setpoint(device, value)

    def shut_device(self, device):
        self.shut.append(device.id)
        return self.inner.shut_device(device)

    def hold_closed(self, device):
        self.held.append(device.id)
        return self.inner.hold_closed(device)


class DaemonTests(unittest.TestCase):
    def _daemon(self, **kwargs):
        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        bus = SpyBus(cfg.devices)
        daemon = IoDaemon(cfg, bus, port=0, **kwargs)
        daemon.start()
        self.addCleanup(daemon.stop)
        return daemon, bus

    def _client(self, port):
        sock = socket.create_connection(("127.0.0.1", port), timeout=2.0)
        sock.settimeout(2.0)
        self.addCleanup(sock.close)
        return sock

    def _lines(self, sock):
        return sock.makefile("r", encoding="utf-8")

    def _read_json(self, stream):
        line = stream.readline()
        self.assertTrue(line, "daemon closed the connection")
        return json.loads(line)

    def _wait_for(self, stream, kind, timeout=6.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            payload = self._read_json(stream)
            if payload.get("type") == kind:
                return payload
        self.fail(f"no {kind} payload within {timeout}s")

    def test_hello_and_state_come_back(self):
        daemon, bus = self._daemon()
        sock = self._client(daemon.port)
        stream = self._lines(sock)
        hello = self._read_json(stream)
        self.assertEqual(hello["type"], "hello")
        self.assertIn("A", hello["devices"])

        sock.sendall(b'{"cmd":"state"}\n')
        payload = self._wait_for(stream, "state")
        self.assertTrue(payload["devices"])

    def test_silent_client_triggers_the_safe_stop(self):
        daemon, bus = self._daemon(client_timeout_s=0.4)
        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello
        sock.sendall(b'{"cmd":"hello"}\n')
        deadline = time.time() + 6.0
        while time.time() < deadline and not daemon._safe_stopped:
            time.sleep(0.1)
        self.assertTrue(daemon._safe_stopped, "daemon never entered safe stop")
        self.assertTrue(bus.shut, "no setpoint zero was written")
        self.assertTrue(bus.held, "valves were not held closed")
        self.assertTrue(any("safe stop" in text for _t, text in daemon.events))

    def test_zero_all_command_writes_every_device(self):
        daemon, bus = self._daemon(client_timeout_s=30.0)
        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello on attach
        sock.sendall(b'{"cmd":"zero_all"}\n')
        payload = self._wait_for(stream, "ack")
        self.assertEqual(payload["type"], "ack")
        self.assertEqual(len(bus.shut), len([d for d in daemon.cfg.devices
                                             if d.enabled]))

    def test_set_is_refused_while_safe_stop_is_active(self):
        daemon, bus = self._daemon(client_timeout_s=0.3)
        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello
        deadline = time.time() + 6.0
        while time.time() < deadline and not daemon._safe_stopped:
            time.sleep(0.1)
        device = daemon.cfg.devices[0]
        sock.sendall((json.dumps({"cmd": "set", "device": device.id,
                                  "value": 1.0}) + "\n").encode())
        payload = self._wait_for(stream, "error")
        self.assertIn("safe stop", payload["message"])
        self.assertFalse(bus.setpoints)

    def test_keep_policy_leaves_the_devices_untouched(self):
        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        cfg.crash_policy = "keep"
        bus = SpyBus(cfg.devices)
        daemon = IoDaemon(cfg, bus, port=0)
        daemon.start()
        self.addCleanup(daemon.stop)
        daemon.safe_stop("test")
        self.assertFalse(bus.shut, "keep policy must not zero setpoints")
        self.assertFalse(bus.held, "keep policy must not close the valves")

    def test_zero_policy_shuts_and_holds(self):
        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        cfg.crash_policy = "zero"
        bus = SpyBus(cfg.devices)
        daemon = IoDaemon(cfg, bus, port=0)
        daemon.start()
        self.addCleanup(daemon.stop)
        daemon.safe_stop("test")
        self.assertTrue(bus.shut, "zero policy must zero the setpoints")
        self.assertTrue(bus.held, "zero policy must close the valves")

    def test_read_only_daemon_never_writes(self):
        daemon, bus = self._daemon(client_timeout_s=0.3, read_only=True)
        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello
        deadline = time.time() + 5.0
        while time.time() < deadline and not daemon.events:
            time.sleep(0.1)
        self.assertFalse(bus.shut)
        self.assertFalse(bus.held)


if __name__ == "__main__":
    unittest.main()
