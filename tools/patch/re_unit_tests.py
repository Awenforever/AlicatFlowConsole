
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")
e = ROOT / "alicat_console" / "engine.py"
t = e.read_text(encoding="utf-8")
old = "from .units import same_unit"
new = "from .units import normalize_unit, same_unit"
assert old in t
t = t.replace(old, new, 1)
e.write_text(t, encoding="utf-8")

# rewrite the two engine unit tests to the retired behaviour
p = ROOT / "tests" / "test_units_write.py"
x = p.read_text(encoding="utf-8")
start = x.find("class EngineUnitChangeTests(unittest.TestCase):")
end = x.find("if __name__", start)
new_block = '''class EngineUnitChangeTests(unittest.TestCase):
    def _engine(self, read_only: bool = False):
        cfg = default_config()
        bus = SimulatorBus(cfg.devices, latency_s=0.0, read_only=read_only)
        engine = Engine(cfg, bus, read_only=read_only)
        conn = engine.connect()
        self.assertTrue(conn.connected, conn.message)
        dev = next(d for d in cfg.devices if d.id == "ch4_main")
        return cfg, engine, dev

    def test_a_device_unit_write_is_refused_by_design(self):
        # Operator decision: the instrument keeps its factory unit and the
        # software converts, so a differing unit must not touch the device.
        cfg, engine, dev = self._engine()
        before = engine.snapshots["ch4_main"].unit_label
        ok, message = engine.change_units("ch4_main", "SLPM")
        self.assertFalse(ok)
        self.assertIn("换算", message)
        self.assertEqual(engine.snapshots["ch4_main"].unit_label, before)

    def test_matching_unit_is_adopted_without_a_write(self):
        cfg, engine, dev = self._engine()
        current = engine.snapshots["ch4_main"].unit_label
        ok, message = engine.change_units("ch4_main", current)
        self.assertTrue(ok, message)
        self.assertEqual(engine.cfg_device_unit("ch4_main"), current)

    def test_read_only_mode_refuses(self):
        cfg, engine, dev = self._engine(read_only=True)
        ok, message = engine.change_units("ch4_main", "SLPM")
        self.assertFalse(ok)
        self.assertIn("只读", message)


'''
x = x[:start] + new_block + x[end:]
p.write_text(x, encoding="utf-8")
print("engine import and unit tests updated")
