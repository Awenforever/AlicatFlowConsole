"""`--daemon` must hand the operator's switches to the daemon process."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))


class DaemonArgumentForwarding(unittest.TestCase):
    def _run(self, argv):
        import alicat_console.app as app_module
        import alicat_console.daemon as daemon_module

        captured = {}

        def fake_main(daemon_argv=None):
            captured["argv"] = list(daemon_argv or [])
            return 0

        original = daemon_module.main
        daemon_module.main = fake_main
        try:
            code = app_module.main(argv)
        finally:
            daemon_module.main = original
        return code, captured.get("argv", [])

    def test_demo_is_forwarded(self):
        # Dropping --demo started the daemon on the real serial bus, so a demo
        # daemon spent its life failing to open COM ports.
        code, argv = self._run(["--daemon", "--demo"])
        self.assertEqual(code, 0)
        self.assertIn("--demo", argv)

    def test_read_only_and_port_are_forwarded(self):
        code, argv = self._run(["--daemon", "--read-only", "--daemon-port", "47811"])
        self.assertEqual(code, 0)
        self.assertIn("--read-only", argv)
        self.assertIn("47811", argv)
        self.assertNotIn("--demo", argv)


if __name__ == "__main__":
    unittest.main()