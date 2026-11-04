"""Independent discovery tests (no serial hardware needed)."""
from __future__ import annotations

import unittest

from alicat_console.config import default_config
from alicat_console.discovery import scan_ports


class DiscoveryTests(unittest.TestCase):
    def test_demo_scan_reports_four_meters_and_air(self) -> None:
        result = scan_ports(default_config(), demo=True)
        self.assertEqual(len(result.devices), 4)
        self.assertTrue(any(d.gas == "Air" for d in result.devices))
        self.assertTrue(all(d.unit_id in "ABCD" for d in result.devices))
        self.assertTrue(all(d.port == "DEMO" for d in result.devices))
        self.assertTrue(all(d.selected for d in result.devices))

    def test_demo_scan_marks_only_configured_enabled_devices(self) -> None:
        cfg = default_config()
        cfg.devices[0].enabled = False
        result = scan_ports(cfg, demo=True)
        self.assertEqual(len(result.devices), 3)
        self.assertNotIn("A", [d.unit_id for d in result.devices])


if __name__ == "__main__":
    unittest.main()
