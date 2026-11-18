from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "tests" / "test_gauge_pressure.py"
t = p.read_text(encoding="utf-8")
old = """    def test_state_carries_both_pressures(self):
        state = build_device_view_state(device(), snapshot(44.81, 14.81))
        self.assertEqual(state.gauge_text, "+206.8 kPa")
        self.assertEqual(state.absolute_text, f"{44.81 * PSI_TO_KPA:.1f} kPa")"""
new = """    def test_state_carries_both_pressures(self):
        state = build_device_view_state(device(), snapshot(44.81, 14.81))
        # The card renders the sign in its own slot, so the text carries the
        # magnitude only and gauge_sign carries the sign.
        self.assertEqual(state.gauge_text, "206.8 kPa")
        self.assertEqual(state.gauge_sign, "+")
        self.assertEqual(state.absolute_text, f"{44.81 * PSI_TO_KPA:.1f} kPa")"""
assert old in t
t = t.replace(old, new, 1)
old2 = """    def test_without_a_zero_only_the_absolute_is_known(self):
        state = build_device_view_state(device(), snapshot(14.81, None))
        self.assertEqual(state.gauge_text, "\\u2014")"""
new2 = """    def test_without_a_zero_only_the_absolute_is_known(self):
        state = build_device_view_state(device(), snapshot(14.81, None))
        self.assertEqual(state.gauge_text, "\\u2014")
        self.assertEqual(state.gauge_sign, "")"""
assert old2 in t
t = t.replace(old2, new2, 1)
p.write_text(t, encoding="utf-8")
print("gauge test updated for the split sign")