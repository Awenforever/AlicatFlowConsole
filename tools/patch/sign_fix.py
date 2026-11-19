from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# 1) the gauge sign takes the same ink as the reading, not an amber warning
t = t.replace('            "font-size:11.8px; color:#B54708; font-weight:600;")',
              '            "font-size:11.8px; color:#667085;")', 1)
t = t.replace('            "font-size:9.5px; color:#B54708; font-weight:600;")',
              '            "font-size:9.5px; color:#667085;")', 1)

# 2) sign hugs the icon and the number: a zero-spacing group
old_list = chr(10).join([
    '        top_meta.addWidget(press_icon)',
    '        top_meta.addWidget(self.pressure_sign)',
    '        top_meta.addWidget(self.pressure_label)',
])
new_list = chr(10).join([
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
assert old_list in t, 'list meta anchor'
t = t.replace(old_list, new_list, 1)

old_grid = chr(10).join([
    '        meta_row.addWidget(press_icon)',
    '        meta_row.addWidget(self.pressure_sign)',
    '        meta_row.addWidget(self.pressure_label)',
])
new_grid = chr(10).join([
    '        meta_row.addWidget(press_icon)',
    '        grid_press = QHBoxLayout()',
    '        grid_press.setContentsMargins(0, 0, 0, 0)',
    '        grid_press.setSpacing(0)',
    '        grid_press.addWidget(self.pressure_sign)',
    '        grid_press.addWidget(self.pressure_label)',
    '        meta_row.addLayout(grid_press)',
])
assert old_grid in t, 'grid meta anchor'
t = t.replace(old_grid, new_grid, 1)

# 3) sign slot narrowed to the glyph itself
t = t.replace('        self.pressure_sign.setFixedWidth(8)',
              '        self.pressure_sign.setFixedWidth(6)', 1)
t = t.replace('        self.pressure_sign.setFixedWidth(7)',
              '        self.pressure_sign.setFixedWidth(5)', 1)
p.write_text(t, encoding='utf-8')
print('sign colour and spacing fixed')