"""Memory guardrails: watchdog ladder, bounded trend, no per-poll copy."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

from alicat_console.memory import MemorySample, Watchdog  # noqa: E402
from tools.legacy_trend_chart import FlowTrendChart, TrendPoint  # noqa: E402

APP = QApplication.instance() or QApplication([])


def sample(private_mb: float) -> MemorySample:
    return MemorySample(working_set_mb=private_mb + 30, private_mb=private_mb,
                        pagefile_mb=private_mb, handles=250)


class WatchdogTests(unittest.TestCase):
    def test_ladder_escalates_once_per_step(self):
        dog = Watchdog()
        self.assertIsNone(dog.update(sample(200)))
        self.assertEqual(dog.update(sample(1600)), "warn")
        self.assertIsNone(dog.update(sample(1700)))      # still warn
        self.assertEqual(dog.update(sample(2600)), "shed")
        self.assertEqual(dog.update(sample(3100)), "exit")

    def test_level_never_steps_back_down(self):
        dog = Watchdog()
        dog.update(sample(2600))
        self.assertIsNone(dog.update(sample(100)))
        self.assertEqual(dog.level, "shed")

    def test_peak_is_remembered(self):
        dog = Watchdog()
        for value in (100, 1700, 900):
            dog.update(sample(value))
        self.assertAlmostEqual(dog.peak_mb, 1700.0)

    def test_levels_match_the_documented_thresholds(self):
        self.assertEqual(sample(1535).level, "ok")
        self.assertEqual(sample(1536).level, "warn")
        self.assertEqual(sample(2560).level, "shed")
        self.assertEqual(sample(3072).level, "exit")


class TrendBufferTests(unittest.TestCase):
    def test_chart_keeps_the_caller_buffer(self):
        chart = FlowTrendChart("#2F6FED", window_s=60.0)
        points = [TrendPoint(1000.0 + i, 1.0, 1.0, 24.0, True) for i in range(10)]
        chart.set_history(points)
        self.assertIs(chart.points, points)   # no per-poll copy

    def test_chart_accepts_a_deque(self):
        from collections import deque

        chart = FlowTrendChart("#2F6FED", window_s=60.0)
        chart.set_history(deque([TrendPoint(1000.0, 1.0, 1.0, 24.0, True)],
                                maxlen=8))
        self.assertEqual(len(chart.points), 1)


if __name__ == "__main__":
    unittest.main()

