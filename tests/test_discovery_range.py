"""Discovery must not turn the LS format code into a full scale.

2026-12-08, ustc-wmw COM4 (Alicat MC-L-500, 500 SCCM): the meter answered
"B +000.00 +000.00 12 SCCM" and the scan reported full_scale = 12.  The 12 is
the display width (its own ??D* table lists "012 02"), so a scanned device now
arrives with no range at all and the operator or the device table supplies it.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.discovery import DiscoveryResult, _probe_port


class FakeTransport:
    """Answers like the real 2026-01 Alicat firmware on COM4."""

    FRAME = "B +014.80 +030.86 +000.00 +000.00 +000.00 +000000.0    CH4"

    def probe(self, letter, timeout_ms=150):
        return self.FRAME if letter == "B" else None

    def transact(self, command, timeout_ms=160, retries=0):
        if command.endswith("LS"):
            return "B +000.00 +000.00 12 SCCM"
        if command.endswith("VE"):
            return ""
        if command.endswith("LV"):
            return "B +000.00 +030.86 +000.00 +000.00 +000.00 +000000.0 CH4"
        return "B M04 Model Number MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA,GAS:Ch4"


class ScanRangeTests(unittest.TestCase):
    def test_scan_leaves_the_range_unknown(self):
        result = DiscoveryResult()
        found = _probe_port(FakeTransport(), "COM4", "", result,
                            stopped=lambda: False, progress=None)
        self.assertEqual(found, 1)
        device = result.devices[0]
        self.assertEqual(device.unit_id, "B")
        self.assertEqual(device.unit, "SCCM")
        self.assertIsNone(device.full_scale,
                          "LS reports a display width; it must never become a range")

    def test_reply_is_kept_for_audit(self):
        result = DiscoveryResult()
        _probe_port(FakeTransport(), "COM4", "", result,
                    stopped=lambda: False, progress=None)
        self.assertIn("12 SCCM", result.devices[0].setpoint_raw)


if __name__ == "__main__":
    unittest.main()
