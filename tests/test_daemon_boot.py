"""Daemon auto-start: probe, spawn, wait, fall back."""
from __future__ import annotations

import unittest
from unittest import mock

from alicat_console import daemon_boot


class DaemonBootTests(unittest.TestCase):
    def test_already_running_uses_it(self):
        with mock.patch.object(daemon_boot, "daemon_reachable", return_value=True):
            self.assertTrue(daemon_boot.ensure_daemon(object()))

    def test_missing_daemon_is_started_then_used(self):
        calls = {"n": 0}
        def reachable(host, port, timeout=0.25):
            calls["n"] += 1
            return calls["n"] > 1
        with mock.patch.object(daemon_boot, "daemon_reachable", side_effect=reachable), \
                mock.patch.object(daemon_boot.subprocess, "Popen") as popen:
            self.assertTrue(daemon_boot.ensure_daemon(object(), wait_s=2.0))
            popen.assert_called_once()

    def test_spawn_failure_falls_back(self):
        with mock.patch.object(daemon_boot, "daemon_reachable", return_value=False), \
                mock.patch.object(daemon_boot.subprocess, "Popen", side_effect=OSError("no")):
            self.assertFalse(daemon_boot.ensure_daemon(object(), wait_s=1.0))


if __name__ == "__main__":
    unittest.main()
