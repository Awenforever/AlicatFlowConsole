
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_source_rebind_guard.py')
t = p.read_text(encoding='utf-8')
old = '''    def test_measured_flow_blocks_even_with_zero_setpoint(self):
        device = self.win._devices[0]
        self._fake_snapshot(device.id, setpoint=0.0,
                            flow=max(1.0, 0.01 * float(device.full_scale or 1.0)))
        self.assertTrue(self.win._live_flow_reason())'''
assert old in t, 'flow test anchor'
new = '''    def test_measured_noise_does_not_block(self):
        # The operator's rule: only a commanded setpoint locks the columns;
        # a noisy measurement at rest is normal and must not.
        device = self.win._devices[0]
        for other in self.win._devices:
            self._fake_snapshot(other.id, setpoint=0.0, flow=0.0)
        self._fake_snapshot(device.id, setpoint=0.0,
                            flow=max(1.0, 0.01 * float(device.full_scale or 1.0)))
        self.assertEqual(self.win._live_flow_reason(), "")'''
t = t.replace(old, new, 1)
t = t.replace('test_change_device_source_refuses_while_live', 'test_change_device_source_refuses_while_commanded', 1)
p.write_text(t, encoding='utf-8')
print('test now matches the setpoint-only rule')
