from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'tests' / 'test_daemon.py'
t = p.read_text(encoding='utf-8')
old = '''    def test_hold_policy_keeps_setpoints(self):
        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        cfg.crash_policy = "hold"
        bus = SpyBus(cfg.devices)
        daemon = IoDaemon(cfg, bus, port=0)
        daemon.start()
        self.addCleanup(daemon.stop)
        daemon.safe_stop("test")
        self.assertFalse(bus.shut, "hold policy must not zero setpoints")
        self.assertTrue(bus.held, "hold policy must still close the valves")'''
assert old in t, 'hold test'
new = '''    def test_keep_policy_leaves_the_devices_untouched(self):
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
        self.assertTrue(bus.held, "zero policy must close the valves")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

q = ROOT / 'tests' / 'test_round22.py'
s = q.read_text(encoding='utf-8')
anchor = 'class DeclaredGasUnitTests(unittest.TestCase):'
assert anchor in s
extra = '''class DeclaredConversionOnceTests(unittest.TestCase):
    def test_declared_conversion_is_not_applied_twice(self):
        from alicat_console.excel_loader import _declared_to_device
        from alicat_console.models import DeviceConfig, MappingConfig
        from alicat_console.units import conversion_factor

        device = DeviceConfig(id="d", label="d", gas="CH4", port_id="p",
                              unit_id="B", unit="SCCM")
        mapping = MappingConfig(device_id="d", sheet="S", column="G",
                                unit="SLPM")
        factor = conversion_factor("SLPM", "SCCM")
        self.assertEqual(factor, 1000.0)
        mapping.scale = factor
        # The binding already put the factor into scale; the value passed in
        # here is already in the device unit, so it must come back unchanged.
        self.assertEqual(_declared_to_device(0.2 * factor, mapping, device), 200.0)

''' + anchor
s = s.replace(anchor, extra, 1)
q.write_text(s, encoding='utf-8')
print('tests updated')
