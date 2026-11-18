
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# probe exposes the captured zero so the rig can confirm it
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")
old = """                        "total": snap.total,"""
new = """                        "total": snap.total,
                        "gauge_zero": snap.gauge_zero,"""
assert old in text, "probe anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

# engine zero-capture unit test
p2 = root / "tests" / "test_gauge_pressure.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """if __name__ == "__main__":"""
new2 = '''class ZeroCaptureTests(unittest.TestCase):
    def _engine(self):
        from alicat_console.engine import Engine
        from alicat_console.models import AppConfig, PortConfig

        cfg = AppConfig(profile_name="t",
                        ports=[PortConfig(id="p", port="COM_NONE")],
                        devices=[device()])
        return Engine(cfg, bus=object())

    def test_zero_is_the_smallest_of_the_first_samples(self):
        engine = self._engine()
        for value in (14.83, 14.79, 14.85, 14.81, 14.80, 14.84):
            zero = engine._capture_zero("d1", value)
        self.assertAlmostEqual(zero, 14.79, places=3)

    def test_zero_is_frozen_after_the_window(self):
        engine = self._engine()
        for _ in range(6):
            engine._capture_zero("d1", 14.8)
        # A later, much lower reading must not move the reference.
        self.assertAlmostEqual(engine._capture_zero("d1", 5.0), 14.8, places=3)

    def test_no_pressure_means_no_zero_yet(self):
        engine = self._engine()
        self.assertIsNone(engine._capture_zero("d1", None))


if __name__ == "__main__":'''
assert old2 in t2
t2 = t2.replace(old2, new2, 1)
p2.write_text(t2, encoding="utf-8")
print("probe field and zero tests added")
