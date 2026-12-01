"""The footer's daemon probe must never block the UI thread."""
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))


class CachedReachability(unittest.TestCase):
    def test_first_call_returns_at_once(self):
        # A refused loopback connect takes ~2 s on Windows; the footer repaints
        # often, so the probe answers from cache and refreshes off-thread.
        from alicat_console.daemon_boot import _REACH, daemon_reachable_cached

        port = 47899
        _REACH.pop(("127.0.0.1", port), None)
        started = time.perf_counter()
        first = daemon_reachable_cached("127.0.0.1", port)
        elapsed = time.perf_counter() - started
        self.assertFalse(first)
        self.assertLess(elapsed, 0.05, "the UI thread may not wait for a connect")

    def test_repeat_calls_are_served_from_the_cache(self):
        from alicat_console.daemon_boot import _REACH, daemon_reachable_cached

        key = ("127.0.0.1", 47898)
        _REACH[key] = (time.monotonic(), True)
        self.assertTrue(daemon_reachable_cached("127.0.0.1", 47898))
        started = time.perf_counter()
        for _ in range(50):
            daemon_reachable_cached("127.0.0.1", 47898)
        self.assertLess(time.perf_counter() - started, 0.2)
        _REACH.pop(key, None)


if __name__ == "__main__":
    unittest.main()