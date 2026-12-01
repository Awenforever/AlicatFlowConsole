"""The streaming probe must never leave a unit addressed as @."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))


class FakeSerial:
    """Answers the baseline poll, then fails while streaming is active."""

    def __init__(self, port, baudrate, timeout=None, write_timeout=None):
        self.port = port
        self.writes = []
        self.pending = b""
        self.calls = 0

    def reset_input_buffer(self):
        self.pending = b""

    def write(self, data):
        text = data.decode()
        self.writes.append(text)
        self.calls += 1
        if text.startswith("@@="):
            self.pending = text[3:].strip().encode() + b" +24.0 +100.0 0 SLPM"
        elif text.startswith("A@=@"):
            self.pending = b""
        else:
            self.pending = b"A +24.0 +100.0 0 SLPM"
        return len(data)

    def read(self, count=1):
        data, self.pending = self.pending, b""
        return data

    def close(self):
        pass


class ProbeRestoresAfterFailure(unittest.TestCase):
    def setUp(self):
        import alicat_console.stream_probe as module

        self.module = module
        self.original = module.serial.Serial
        self.fakes = []

        def factory(*args, **kwargs):
            fake = FakeSerial(*args, **kwargs)
            self.fakes.append(fake)
            return fake

        module.serial.Serial = factory

    def tearDown(self):
        self.module.serial.Serial = self.original

    def test_streaming_error_still_restores_the_address(self):
        from alicat_console.models import DeviceConfig

        class Cfg:
            ports = [type("P", (), {"id": "p", "port": "COM9"})()]

        device = DeviceConfig(id="d", port_id="p", label="L", unit_id="A",
                              gas="N2", unit="SLPM", full_scale=100.0)
        original_read = self.module._read_for
        self.module._read_for = lambda ser, seconds: (_ for _ in ()).throw(
            OSError("cable pulled"))
        try:
            result = self.module.probe_unit(Cfg(), device)
        finally:
            self.module._read_for = original_read
        self.assertIn("cable pulled", result["note"])
        writes = "".join(self.fakes[0].writes)
        self.assertIn("@@=A", writes, "the restore command must still be sent")

    def test_missing_port_is_a_note_not_a_crash(self):
        from alicat_console.models import DeviceConfig

        class Cfg:
            ports = [type("P", (), {"id": "p", "port": "COM404"})()]

        def boom(*args, **kwargs):
            raise self.module.serial.SerialException("no such port")

        self.module.serial.Serial = boom
        device = DeviceConfig(id="d", port_id="p", label="L", unit_id="A",
                              gas="N2", unit="SLPM", full_scale=100.0)
        result = self.module.probe_unit(Cfg(), device)
        self.assertIn("no such port", result["note"])
        self.assertFalse(result["restored"])


if __name__ == "__main__":
    unittest.main()