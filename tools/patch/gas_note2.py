
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\view_state.py')
t = p.read_text(encoding='utf-8')
old = '''    # Derived physics for the card's reserved strip (empty when not flowing).'''
assert old in t, 'field anchor'
new = '''    # Gas has not been written to the device yet (neutral, not an alarm).
    gas_note: str = ""
    # Derived physics for the card's reserved strip (empty when not flowing).'''
t = t.replace(old, new, 1)

old2 = '''    return DeviceViewState(
        device_id=device.id,'''
assert old2 in t, 'ctor anchor'
new2 = '''    return DeviceViewState(
        gas_note=gas_note,
        device_id=device.id,'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('gas_note carried on the state')
