"""One rule for "is the link up" across worker and window."""
import os, sys, unittest

ROOT = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceSnapshot, link_health


def snap(device_id, online):
    return DeviceSnapshot(device_id=device_id, unit_id="A", online=online)


class LinkHealth(unittest.TestCase):
    def test_all_online_is_ready(self):
        self.assertEqual(link_health([snap("a", True), snap("b", True)]),
                         ("ready", 2, 2))

    def test_any_offline_is_degraded(self):
        self.assertEqual(link_health([snap("a", True), snap("b", False)]),
                         ("degraded", 1, 2))

    def test_all_offline_is_degraded(self):
        self.assertEqual(link_health([snap("a", False)]), ("degraded", 0, 1))

    def test_no_devices_is_not_ready(self):
        self.assertEqual(link_health([]), ("degraded", 0, 0))
        self.assertEqual(link_health(None), ("degraded", 0, 0))

    def test_worker_and_window_share_the_rule(self):
        import inspect

        from alicat_console import worker

        source = inspect.getsource(worker)
        self.assertIn("link_health(", source)
        self.assertNotIn('"ready" if online == total', source)


if __name__ == "__main__":
    unittest.main()
