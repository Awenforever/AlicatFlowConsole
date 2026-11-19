from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# the header identifies the unit; the serial lives in the tooltip
old = '        self._identity_text = f"Unit {device.unit_id} · {detail}"'
assert old in t, 'identity anchor'
new = chr(10).join([
    '        # The header carries the Unit id only.  The serial is machine detail',
    '        # the operator never needs at a glance, and it used to eat the width',
    '        # the readings row needs.',
    '        self._identity_text = f"Unit {device.unit_id}"',
])
t = t.replace(old, new, 1)

old2 = chr(10).join([
    '        self.identity = ElidedLabel(',
    '            f"Unit {device.unit_id}" if self.is_grid else self._identity_text',
    '        )',
])
assert old2 in t, 'label anchor'
new2 = chr(10).join([
    '        self.identity = ElidedLabel(self._identity_text)',
])
t = t.replace(old2, new2, 1)

old3 = chr(10).join([
    '        if self.is_grid:',
    '            # The grid header has no room for the identity string; the',
    '            # tooltip keeps it discoverable.',
    '            self.identity.setVisible(False)',
    '            top.addStretch(1)',
    '        else:',
    '            top.addWidget(self.identity, 1)',
])
assert old3 in t, 'layout anchor'
new3 = chr(10).join([
    '        # Grid tiles show the unit beside the gas name as well: it is two',
    '        # words of grey text, and without it a tile cannot be told from its',
    '        # neighbour on another port.',
    '        if self.is_grid:',
    '            self.identity.setSizePolicy(QSizePolicy.Preferred,',
    '                                        QSizePolicy.Preferred)',
    '            top.addSpacing(4)',
    '            top.addWidget(self.identity, 0)',
    '            top.addStretch(1)',
    '        else:',
    '            top.addWidget(self.identity, 1)',
])
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('T41 applied')