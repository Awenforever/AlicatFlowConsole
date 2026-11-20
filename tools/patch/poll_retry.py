
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\bus.py')
t = p.read_text(encoding='utf-8')
old = '''    def poll_device(self, device: DeviceConfig) -> Frame:
        t = self._transport(device)
        line = t.transact(build_poll(device.unit_id))'''
assert old in t, 'poll anchor'
new = '''    def poll_device(self, device: DeviceConfig) -> Frame:
        t = self._transport(device)
        # A poll repeats every 200 ms, so retrying it inside the same round only
        # makes one silent unit hold the bus: with retries=2 and a 450 ms
        # timeout the other devices on the same port waited 1.35 s per round.
        # One attempt per round; the next round is the retry.
        line = t.transact(build_poll(device.unit_id), retries=0)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('polls no longer retry inside a round')
