"""Device precision parsing and half-up rounding."""
from __future__ import annotations

import unittest

from alicat_console.protocol import (
    build_setpoint, infer_setpoint_decimals, round_to_decimals,
)


class PrecisionTests(unittest.TestCase):
    def test_infer_decimals_from_setpoint_token(self) -> None:
        self.assertEqual(
            infer_setpoint_decimals("A +001.00 +024.0 +010.000 +010.000 +010.0000 Air"),
            4,
        )
        self.assertEqual(
            infer_setpoint_decimals("A +001.00 +024.0 +010.000 +010.000 +010.00 Air"),
            2,
        )
        self.assertEqual(infer_setpoint_decimals("A 1 2 3 4 5 Air"), 0)
        self.assertEqual(infer_setpoint_decimals("garbage"), 4)

    def test_round_half_up(self) -> None:
        self.assertEqual(round_to_decimals(1.23445, 4), 1.2345)
        self.assertEqual(round_to_decimals(196.69983, 3), 196.7)
        self.assertEqual(round_to_decimals(196.69983, 0), 197.0)

    def test_build_setpoint_uses_device_precision(self) -> None:
        self.assertEqual(build_setpoint("a", 1.23456, 3), "AS1.235")
        self.assertEqual(build_setpoint("B", 12.6, 0), "BS13")
        self.assertEqual(build_setpoint("C", 1.2, 4), "CS1.2000")


if __name__ == "__main__":
    unittest.main()
