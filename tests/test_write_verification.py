"""A damaged write reply is verified by read-back, never by resending."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig, PortConfig, AppConfig
from alicat_console.bus import AlicatBus


class FakeTransport:
    """Answers a damaged reply to the write, then a clean poll showing 0.60."""

    cfg = PortConfig(id="p", port="COM99", baud=19200)

    def __init__(self, confirm):
        self.confirm = confirm
        self.commands = []

    def transact(self, command, timeout_ms=None, retries=None):
        self.commands.append(command)
        write = command.startswith("FS") or (
            command.startswith("F ") and len(command) > 2)
        if write:
            from alicat_console.protocol import ProtocolError
            raise ProtocolError("响应含无效字节，疑似串口噪声")
        value = "+000.60" if self.confirm else "+000.00"
        return f"F +014.82 +018.9 {value} {value} {value}   C2H4"


class WriteVerificationTests(unittest.TestCase):
    def make_bus(self, confirm):
        device = DeviceConfig(id="f", label="F", gas="C2H4", port_id="p",
                              unit_id="F", unit="SCCM", full_scale=12.0,
                              max_setpoint=12.0, decimals=2)
        cfg = AppConfig(ports=[PortConfig(id="p", port="COM99")], devices=[device])
        bus = AlicatBus(cfg, read_only=False)
        bus.connected = True
        fake = FakeTransport(confirm)
        bus.transports = {"p": fake}
        bus._transport = lambda dev: fake
        return bus, device, fake

    def test_damaged_reply_confirmed_by_readback(self):
        bus, device, fake = self.make_bus(confirm=True)
        frame = bus.set_setpoint(device, 0.6)
        self.assertAlmostEqual(frame.setpoint, 0.6, places=2)
        # Exactly one write, then one read: no resend.
        writes = [c for c in fake.commands if c.startswith("FS")]
        self.assertEqual(len(writes), 1, fake.commands)
        self.assertTrue(bus.last_write_note)

    def test_unconfirmed_write_reports_without_resending(self):
        bus, device, fake = self.make_bus(confirm=False)
        with self.assertRaises(Exception):
            bus.set_setpoint(device, 0.6)
        writes = [c for c in fake.commands if c.startswith("FS")]
        self.assertEqual(len(writes), 1, fake.commands)


if __name__ == "__main__":
    unittest.main()
