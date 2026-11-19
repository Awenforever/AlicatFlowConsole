from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')

# 1) AdaptiveLabel must ask for a new width when its full text changes
c = root / 'alicat_console' / 'ui' / 'components.py'
ct = c.read_text(encoding='utf-8')
anchor = '    def sizeHint(self):  # noqa: N802 - Qt API'
assert anchor in ct, 'adaptive anchor'
addition = chr(10).join([
    '    def setText(self, text: str) -> None:  # noqa: N802 - Qt API',
    '        """Ask for a new width when the reading changes.',
    '',
    '        ElidedLabel re-elides against the current width, which does not',
    '        invalidate the layout; without this a label measured while it held',
    '        "—" stayed at that width for the whole session and every later',
    '        reading was cut to "17.3 …".',
    '        """',
    '        super().setText(text)',
    '        self.updateGeometry()',
    '',
    '',
])
ct = ct.replace(anchor, addition + anchor, 1)
c.write_text(ct, encoding='utf-8')

# 2) icon, sign and number in one zero-spacing group
m = root / 'alicat_console' / 'ui' / 'main_window.py'
mt = m.read_text(encoding='utf-8')
old_list = chr(10).join([
    '        top_meta.addWidget(press_icon)',
    '        # The reserved sign column must not open a gap between the icon',
    '        # and the number: sign and value share one zero-spacing group.',
    '        press_group = QHBoxLayout()',
    '        press_group.setContentsMargins(0, 0, 0, 0)',
    '        press_group.setSpacing(0)',
    '        press_group.addWidget(self.pressure_sign)',
    '        press_group.addWidget(self.pressure_label)',
    '        top_meta.addLayout(press_group)',
])
new_list = chr(10).join([
    '        # Icon, sign and number are one zero-spacing group: the reserved',
    '        # sign column must not push the number away from its icon.',
    '        press_group = QHBoxLayout()',
    '        press_group.setContentsMargins(0, 0, 0, 0)',
    '        press_group.setSpacing(0)',
    '        press_group.addWidget(press_icon)',
    '        press_group.addWidget(self.pressure_sign)',
    '        press_group.addWidget(self.pressure_label)',
    '        top_meta.addLayout(press_group)',
])
assert old_list in mt, 'list group anchor'
mt = mt.replace(old_list, new_list, 1)

old_grid = chr(10).join([
    '        meta_row.addWidget(press_icon)',
    '        grid_press = QHBoxLayout()',
    '        grid_press.setContentsMargins(0, 0, 0, 0)',
    '        grid_press.setSpacing(0)',
    '        grid_press.addWidget(self.pressure_sign)',
    '        grid_press.addWidget(self.pressure_label)',
    '        meta_row.addLayout(grid_press)',
])
new_grid = chr(10).join([
    '        grid_press = QHBoxLayout()',
    '        grid_press.setContentsMargins(0, 0, 0, 0)',
    '        grid_press.setSpacing(0)',
    '        grid_press.addWidget(press_icon)',
    '        grid_press.addWidget(self.pressure_sign)',
    '        grid_press.addWidget(self.pressure_label)',
    '        meta_row.addLayout(grid_press)',
])
assert old_grid in mt, 'grid group anchor'
mt = mt.replace(old_grid, new_grid, 1)
m.write_text(mt, encoding='utf-8')
print('label growth and tight pressure group applied')