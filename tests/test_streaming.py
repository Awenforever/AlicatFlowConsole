"""Streaming primitives and the frame format that has no unit prefix."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig
from alicat_console.protocol import parse_stream_frame


def device(unit="F"):
    return DeviceConfig(id=unit, unit_id=unit, label=unit, gas="C2H4",
                        port_id="COM11")


class StreamFrameTests(unittest.TestCase):
    def test_unprefixed_stream_frame_parses(self):
        frame = parse_stream_frame(
            " +014.84 +019.02 +000.00 +000.00 +000.00   C2H4", "F")
        self.assertEqual(frame.unit_id, "F")
        self.assertAlmostEqual(frame.pressure, 14.84, places=2)
        self.assertAlmostEqual(frame.mass_flow, 0.0, places=3)
        self.assertEqual(frame.gas, "C2H4")

    def test_prefixed_frame_is_not_a_stream_frame(self):
        from alicat_console.protocol import FrameNoiseError

        with self.assertRaises(FrameNoiseError):
            parse_stream_frame(
                "F +014.84 +019.02 +000.00 +000.00 +000.00   C2H4", "F")


class StreamingBusTests(unittest.TestCase):
    class FakeTransport:
        def __init__(self):
            self.commands = []

        def transact(self, command, retries=0):
            self.commands.append(command)
            return "ok"

    def _bus(self):
        from alicat_console.bus import AlicatBus

        bus = AlicatBus.__new__(AlicatBus)
        bus._streaming = set()
        bus.read_only = False
        fake = self.FakeTransport()
        bus._transport = lambda device: fake
        return bus, fake

    def test_start_sends_the_address_assignment(self):
        bus, fake = self._bus()
        bus.start_stream(device("F"))
        self.assertEqual(fake.commands, ["F@=@"])
        self.assertIn("F", bus.streaming_devices())

    def test_stop_restores_the_unit_id(self):
        bus, fake = self._bus()
        bus.start_stream(device("F"))
        bus.stop_stream(device("F"))
        self.assertEqual(fake.commands[-1], "@@=F")
        self.assertNotIn("F", bus.streaming_devices())

    def test_stop_retries_once_when_the_first_restore_fails(self):
        bus, fake = self._bus()
        bus.start_stream(device("F"))
        calls = {"n": 0}
        original = fake.transact

        def flaky(command, retries=0):
            if command.startswith("@@="):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise RuntimeError("timeout")
            return original(command, retries)

        from alicat_console.bus import AlicatBus

        bus2 = AlicatBus.__new__(AlicatBus)
        bus2._streaming = {"F"}
        bus2.read_only = False
        bus2._transport = lambda device: type("T", (), {"transact": staticmethod(flaky)})()
        bus2.stop_stream(device("F"))
        self.assertEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
