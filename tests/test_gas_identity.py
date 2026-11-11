"""Gas identity: CO must never be accepted as CO2."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alicat_console.protocol import gas_matches  # noqa: E402


class GasIdentityTests(unittest.TestCase):
    def test_prefix_species_are_not_the_same_gas(self):
        for configured, readback in (("CO", "CO2"), ("CO2", "CO"),
                                     ("N2", "N2O"), ("N2O", "N2")):
            with self.subTest(pair=(configured, readback)):
                self.assertFalse(gas_matches(configured, readback))

    def test_aliases_and_exact_codes_still_match(self):
        self.assertTrue(gas_matches("methane", "CH4"))
        self.assertTrue(gas_matches("CH4", "CH4"))
        self.assertTrue(gas_matches("Air", "AIR"))

    def test_a_short_firmware_suffix_is_tolerated(self):
        self.assertTrue(gas_matches("CH4", "CH4A"))

    def test_missing_values(self):
        self.assertTrue(gas_matches("", "CH4"))     # nothing configured
        self.assertFalse(gas_matches("CH4", ""))    # device said nothing


if __name__ == "__main__":
    unittest.main()
