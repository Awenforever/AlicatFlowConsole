from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    '        # The header carries the Unit id only.  The serial is machine detail',
    '        # the operator never needs at a glance, and it used to eat the width',
    '        # the readings row needs.',
    '        self._identity_text = f"Unit {device.unit_id}"',
    '        self.identity = ElidedLabel(self._identity_text)',
])
assert old in t, 'identity anchor'
new = chr(10).join([
    '        # The list row has room for the nameplate, so it keeps it.  A grid',
    '        # tile shows the Unit id alone: the serial would crowd the tile.',
    '        self._identity_list = f"Unit {device.unit_id} · {detail}"',
    '        self._identity_grid = f"Unit {device.unit_id}"',
    '        self._identity_text = (self._identity_grid if self.is_grid',
    '                               else self._identity_list)',
    '        self.identity = ElidedLabel(self._identity_text)',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('list identity restored')