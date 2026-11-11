import unittest

from alicat_console.units import (
    FLOW_UNITS,
    conversion_factor,
    normalize_unit,
    same_unit,
)


class FlowUnitTableTest(unittest.TestCase):
    def test_menu_is_derived_from_the_table(self):
        #The dropdown used to hardcode five names and had no SLPM.
        self.assertIn('SLPM', FLOW_UNITS)
        self.assertIn('SCCM', FLOW_UNITS)

    def test_slpm_to_sccm(self):
        self.assertEqual(conversion_factor('SLPM', 'SCCM'), 1000.0)

    def test_sccm_to_slpm(self):
        self.assertAlmostEqual(conversion_factor('SCCM', 'SLPM'), 0.001)

    def test_identity(self):
        self.assertEqual(conversion_factor('LPM', 'LPM'), 1.0)

    def test_unknown_unit_returns_none(self):
        # A pressure unit is not a flow unit: refuse instead of guessing.
        self.assertIsNone(conversion_factor('PSIA', 'SCCM'))
        self.assertIsNone(conversion_factor('', 'SCCM'))

    def test_case_and_space_insensitive(self):
        self.assertEqual(normalize_unit(' slpm '), 'SLPM')
        self.assertTrue(same_unit('sccm', ' SCCM '))
        self.assertFalse(same_unit('SCCM', 'SLPM'))


if __name__ == '__main__':
    unittest.main()
