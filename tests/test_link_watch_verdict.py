"""link-watch must only pass when a device really dropped and came back."""
from __future__ import annotations

import unittest

from tools.bench_check import _link_verdict


def ev(device, online, t=0.0):
    return {"t": t, "device": device, "online": online, "error": "" if online else "timeout"}


class LinkVerdictTests(unittest.TestCase):
    def test_online_offline_online_is_a_pass(self):
        events = [ev("air_e", True, 0.1), ev("ch4_b", True, 0.2),
                  ev("ch4_b", False, 3.0), ev("ch4_b", True, 13.0)]
        verdict = _link_verdict(events)
        self.assertTrue(verdict["ok"])
        self.assertEqual(verdict["recovered"], ["ch4_b"])

    def test_initial_offline_plus_online_is_not_a_pass(self):
        # What the 2026-12-16 22:47 run recorded: air_e timed out on the first
        # poll, ch4_b answered, nothing was unplugged.  That must not pass.
        events = [ev("air_e", False, 0.5), ev("ch4_b", True, 0.6)]
        verdict = _link_verdict(events)
        self.assertFalse(verdict["ok"])
        self.assertEqual(verdict["recovered"], [])

    def test_offline_without_recovery_is_not_a_pass(self):
        events = [ev("air_e", True), ev("ch4_b", True), ev("ch4_b", False, 4.0)]
        self.assertFalse(_link_verdict(events)["ok"])

    def test_device_already_offline_at_start_does_not_count(self):
        events = [ev("ch4_b", False, 0.1), ev("ch4_b", True, 5.0),
                  ev("ch4_b", False, 8.0), ev("ch4_b", True, 18.0)]
        self.assertFalse(_link_verdict(events)["ok"])

    def test_recovery_on_either_device_passes(self):
        events = [ev("air_e", True), ev("air_e", False, 3.0), ev("air_e", True, 14.0),
                  ev("ch4_b", True)]
        verdict = _link_verdict(events)
        self.assertTrue(verdict["ok"])
        self.assertEqual(verdict["recovered"], ["air_e"])

    def test_no_events_is_not_a_pass(self):
        self.assertFalse(_link_verdict([])["ok"])


if __name__ == "__main__":
    unittest.main()
