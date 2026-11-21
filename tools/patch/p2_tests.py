
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# dialect probe test
p = ROOT / 'tests' / 'test_frame_noise.py'
t = p.read_text(encoding='utf-8')
marker = 'if __name__ == "__main__":'
assert marker in t
t = t.replace(marker, '''class DialectProbeTests(unittest.TestCase):
    def _bus(self, reply=None, raises=False):
        from alicat_console.bus import AlicatBus

        bus = AlicatBus.__new__(AlicatBus)

        class Fake:
            def transact(self, command, retries=0):
                if raises:
                    raise RuntimeError("no answer")
                return reply

        bus._transport = lambda device: Fake()
        return bus

    def test_new_firmware_speaks_text(self):
        from alicat_console.models import DeviceConfig

        bus = self._bus("10v23.0-R24")
        self.assertEqual(
            bus.detect_setpoint_dialect(DeviceConfig(id="d", unit_id="B")),
            "text")

    def test_gp_firmware_speaks_counts(self):
        from alicat_console.models import DeviceConfig

        bus = self._bus("?")
        self.assertEqual(
            bus.detect_setpoint_dialect(DeviceConfig(id="d", unit_id="A")),
            "counts")

    def test_silence_speaks_counts(self):
        from alicat_console.models import DeviceConfig

        bus = self._bus(raises=True)
        self.assertEqual(
            bus.detect_setpoint_dialect(DeviceConfig(id="d", unit_id="A")),
            "counts")


if __name__ == "__main__":''')
p.write_text(t, encoding='utf-8')

# crash policy hold
p = ROOT / 'tests' / 'test_daemon.py'
t = p.read_text(encoding='utf-8')
t = t.replace('''    def test_read_only_daemon_never_writes(self):''',
'''    def test_hold_policy_keeps_setpoints(self):
        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        cfg.crash_policy = "hold"
        bus = SpyBus(cfg.devices)
        daemon = IoDaemon(cfg, bus, port=0)
        daemon.start()
        self.addCleanup(daemon.stop)
        daemon.safe_stop("test")
        self.assertFalse(bus.shut, "hold policy must not zero setpoints")
        self.assertTrue(bus.held, "hold policy must still close the valves")

    def test_read_only_daemon_never_writes(self):''')
p.write_text(t, encoding='utf-8')
print('dialect and policy tests added')
