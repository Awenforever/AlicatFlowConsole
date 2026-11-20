
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_alerts.py')
t = p.read_text(encoding='utf-8')

# a real alarm instead of the gas mismatch (which is now a neutral note)
t = t.replace('card.update_snapshot(snapshot(475.0, gas="N2"), 475.0)',
              'card.update_snapshot(snapshot(475.0, status=("ADC",)), 475.0)')
t = t.replace('self.assertIn("气体不一致", card.alert.fullText())',
              'self.assertIn("设备故障", card.alert.fullText())')
t = t.replace('state = self._state(gas="N2")',
              'state = self._state(status=("ADC",))')
t = t.replace('self.assertIn("气体不一致", host.lines[0][1])',
              'self.assertIn("设备故障", host.lines[0][1])')
t = t.replace('''        # Gas mismatch is severe, so this one is the red banner; either alarm
        # colour is fine, the neutral hint blue is not.''',
              '''        # A critical device fault is the red banner; the neutral hint blue is
        # not acceptable for it.''')

# and pin the new semantics explicitly
old = '''    def test_grid_view_also_shows_the_alert(self):'''
assert old in t, 'anchor'
new = '''    def test_a_gas_difference_is_a_note_not_an_alarm(self):
        # The expectation is a setpoint, the frame reports what the meter is
        # configured with; before a gas write they differ by definition, so
        # this must never raise an alarm (preflight refuses to apply instead).
        state = build_device_view_state(
            DEVICE, snapshot(475.0, gas="N2"), None, None, 2.0)
        self.assertEqual(state.alarms, ())
        self.assertEqual(state.status_tone, "ok")
        self.assertIn("设备气体 N2", state.gas_note)

    def test_grid_view_also_shows_the_alert(self):'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('alert tests use a real fault and pin the gas note')
