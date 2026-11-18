from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "tests" / "test_gauge_pressure.py"
t = p.read_text(encoding="utf-8")
old = """class ZeroCaptureTests(unittest.TestCase):
    def _engine(self):"""
new = """class ZeroCaptureTests(unittest.TestCase):
    def _engine(self):"""
assert old in t

# replace the two old zero-window tests with window-average behaviour
old2 = """    def test_zero_is_the_smallest_of_the_first_samples(self):
        engine = self._engine()
        for value in (14.83, 14.79, 14.85, 14.81, 14.80, 14.84):
            zero = engine._capture_zero("d1", value)
        self.assertAlmostEqual(zero, 14.79, places=3)

    def test_zero_is_frozen_after_the_window(self):
        engine = self._engine()
        for _ in range(6):
            engine._capture_zero("d1", 14.8)
        # A later, much lower reading must not move the reference.
        self.assertAlmostEqual(engine._capture_zero("d1", 5.0), 14.8, places=3)"""
new2 = """    def test_zero_is_the_mean_of_the_window(self):
        engine = self._engine()
        engine.ZERO_WINDOW_S = 0.0   # close the window on the second sample
        engine._capture_zero("d1", 14.80)
        zero = engine._capture_zero("d1", 14.84)
        self.assertAlmostEqual(zero, 14.82, places=4)

    def test_running_mean_is_used_before_the_window_closes(self):
        engine = self._engine()
        engine.ZERO_WINDOW_S = 999.0
        first = engine._capture_zero("d1", 14.80)
        second = engine._capture_zero("d1", 14.90)
        self.assertAlmostEqual(first, 14.80, places=4)
        self.assertAlmostEqual(second, 14.85, places=4)

    def test_zero_is_frozen_once_the_window_closes(self):
        engine = self._engine()
        engine.ZERO_WINDOW_S = 0.0
        engine._capture_zero("d1", 14.8)
        engine._capture_zero("d1", 14.8)
        # A much lower reading afterwards must not move the reference.
        self.assertAlmostEqual(engine._capture_zero("d1", 5.0), 14.8, places=3)"""
assert old2 in t, "zero tests anchor"
t = t.replace(old2, new2, 1)
p.write_text(t, encoding="utf-8")
print("T19 tests updated")