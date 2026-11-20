
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_alerts.py')
t = p.read_text(encoding='utf-8')
old = '''        for gas in ("N2", "CH4", "N2", "CH4", "N2"):
            self.log_alarms(host, DEVICE, self._state(gas=gas))'''
assert old in t, 'flap anchor'
new = '''        # A real fault that flaps in and out must still produce one line.
        for status in (("ADC",), (), ("ADC",), (), ("ADC",)):
            self.log_alarms(host, DEVICE, self._state(status=status))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('flapping test uses a real fault')
