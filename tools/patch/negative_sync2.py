
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        spike = state.online and self._transient_spike(state)'''
assert old in t, 'spike anchor'
new = '''        spike = state.online and self._transient_spike(state)
        if getattr(self, "_was_negative", False) and not negative:
            # Coming back from a negative excursion is a recovery, not a
            # transient: the jump from -x to 0 must not re-latch the red that
            # the sign has just given up.
            self._spike_until = 0.0
            spike = False'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('recovery from negative is not a spike')
