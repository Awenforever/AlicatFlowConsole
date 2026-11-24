# -*- coding: utf-8 -*-
from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

p = ROOT / 'tests' / 'test_units_write.py'
t = p.read_text(encoding='utf-8')
t = t.replace('from alicat_console.protocol import build_unit_select  # noqa: E402',
              'from alicat_console.protocol import build_default_unit  # noqa: E402')
old = '''class UnitSelectCommandTests(unittest.TestCase):
    def test_the_wire_format_is_the_gp_prefix(self):
        self.assertEqual(build_unit_select("a", "slpm"), "A$$SLPM")

    def test_an_empty_unit_is_refused(self):
        from alicat_console.protocol import ProtocolError

        with self.assertRaises(ProtocolError):
            build_unit_select("A", "  ")'''
new = '''class UnitSelectCommandTests(unittest.TestCase):
    def test_the_wire_format_is_fps(self):
        self.assertEqual(build_default_unit("a", 5, 7), "A FPS 1 0 0 5 7")

    def test_an_unknown_unit_has_no_fps_code(self):
        from alicat_console.units import fps_target

        with self.assertRaises(ValueError):
            fps_target("BANANAS")'''
assert old in t, 'unit test block not found'
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

p2 = ROOT / 'tests' / 'test_physics_and_tare.py'
t2 = p2.read_text(encoding='utf-8')
old2 = '''    def test_command_shape(self):
        self.assertEqual(build_tare("a"), "A$$T")
        self.assertEqual(build_tare(" B "), "B$$T")'''
new2 = '''    def test_command_shape(self):
        # FlowVision 2.2.1: Flow.Tare sends $$V; $$T is the totalizer reset.
        self.assertEqual(build_tare("a"), "A$$V")
        self.assertEqual(build_tare(" B "), "B$$V")

    def test_pressure_tare_and_totalizer_reset_are_distinct(self):
        from alicat_console.protocol import build_pressure_tare, build_totalizer_reset

        self.assertEqual(build_pressure_tare("A"), "A$$P")
        self.assertEqual(build_totalizer_reset("A"), "A$$T")'''
assert old2 in t2, 'tare test block not found'
t2 = t2.replace(old2, new2, 1)
p2.write_text(t2, encoding='utf-8')
print('tests updated')
