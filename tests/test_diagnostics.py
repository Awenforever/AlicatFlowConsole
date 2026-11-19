"""Diagnostics that must work before the hardware does."""
import unittest
from unittest import mock

from alicat_console import portinfo
from alicat_console.linkwatch import LinkWatchdog


class _Snap:
    def __init__(self, device_id, unit_id, online):
        self.device_id = device_id
        self.unit_id = unit_id
        self.online = online


class LinkWatchdogTests(unittest.TestCase):
    def _clock(self, values):
        it = iter(values)
        return lambda: next(it)

    def test_silence_warns_once_and_recovery_reports_the_gap(self):
        clock = self._clock([0.0, 1.0, 5.0, 6.0, 9.0])
        dog = LinkWatchdog(threshold_s=3.0, clock=clock)
        self.assertEqual(dog.observe([_Snap("d", "B", True)]), [])
        self.assertEqual(dog.observe([_Snap("d", "B", False)]), [])
        warned = dog.observe([_Snap("d", "B", False)])
        self.assertEqual(len(warned), 1)
        self.assertEqual(warned[0][0], "WARN")
        self.assertIn("B", warned[0][1])
        self.assertEqual(dog.observe([_Snap("d", "B", False)]), [])
        back = dog.observe([_Snap("d", "B", True)])
        self.assertEqual(len(back), 1)
        self.assertEqual(back[0][0], "INFO")
        self.assertIn("恢复应答", back[0][1])

    def test_a_device_that_never_answered_still_warns(self):
        clock = self._clock([0.0, 4.0])
        dog = LinkWatchdog(threshold_s=3.0, clock=clock)
        self.assertEqual(dog.observe([_Snap("d", "A", False)]), [])
        events = dog.observe([_Snap("d", "A", False)])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0][0], "WARN")

    def test_reset_forgets_every_episode(self):
        clock = self._clock([0.0, 1.0, 9.0])
        dog = LinkWatchdog(threshold_s=3.0, clock=clock)
        dog.observe([_Snap("d", "B", True)])
        dog.reset()
        # The clock restarts from the first observation after the reset, so a
        # fresh silence is not immediately reported as an old outage.
        self.assertEqual(dog.observe([_Snap("d", "B", False)]), [])
        self.assertEqual(len(dog.observe([_Snap("d", "B", False)])), 1)


class PortInfoTests(unittest.TestCase):
    def test_a_missing_port_is_reported_as_absent(self):
        cfg = mock.Mock(port="COM12", serial="ABBCDSQPA")
        with mock.patch.object(portinfo, "present_ports", return_value={}), \
                mock.patch.object(portinfo, "running_apps", return_value=[]):
            payload = portinfo.report([cfg])
        row = payload["ports"][0]
        self.assertFalse(row["present"])
        self.assertEqual(row["error_kind"], "absent")
        self.assertIn("不存在", row["verdict"])

    def test_a_held_port_is_reported_as_in_use(self):
        cfg = mock.Mock(port="COM13", serial="")
        facts = {"COM13": {"device": "Prolific USB", "serial": "X", "vid_pid": "067B:2303"}}
        with mock.patch.object(portinfo, "present_ports", return_value=facts), \
                mock.patch.object(portinfo, "probe",
                                  return_value=(False, "in-use", "拒绝访问。")), \
                mock.patch.object(portinfo, "running_apps",
                                  return_value=["FlowVision.exe"]):
            payload = portinfo.report([cfg])
        row = payload["ports"][0]
        self.assertTrue(row["present"])
        self.assertEqual(row["error_kind"], "in-use")
        self.assertIn("占用", row["verdict"])
        text = portinfo.render(payload)
        self.assertIn("FlowVision.exe", text)
        self.assertIn("COM13", text)

    def test_a_serial_mismatch_is_called_out(self):
        cfg = mock.Mock(port="COM12", serial="EXPECTED")
        facts = {"COM12": {"device": "FTDI", "serial": "OTHER", "vid_pid": "0403:6001"}}
        with mock.patch.object(portinfo, "present_ports", return_value=facts), \
                mock.patch.object(portinfo, "probe", return_value=(True, "", "")), \
                mock.patch.object(portinfo, "running_apps", return_value=[]):
            payload = portinfo.report([cfg])
        row = payload["ports"][0]
        self.assertFalse(row["serial_matches"])
        self.assertIn("不一致", portinfo.render(payload))


if __name__ == "__main__":
    unittest.main()
