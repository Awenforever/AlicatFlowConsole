
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# device dialog: remember the declared unit with the header
p = ROOT / 'alicat_console' / 'ui' / 'device_dialog.py'
t = p.read_text(encoding='utf-8')
old = '''        mapping.header = dict(self.available_columns).get(column, mapping.header or column)'''
assert old in t, 'dialog anchor'
new = '''        mapping.header = dict(self.available_columns).get(column, mapping.header or column)
        from ..units import parse_declared_unit
        mapping.unit = parse_declared_unit(mapping.header) or mapping.unit'''
t = t.replace(old, new, 1)
old2 = '''        mapping.header = headers.get(column, mapping.header or column)'''
if old2 in t:
    t = t.replace(old2, old2 + '''
        from ..units import parse_declared_unit as _pdu
        mapping.unit = _pdu(mapping.header) or mapping.unit''', 1)
p.write_text(t, encoding='utf-8')

# main window: same when a column is bound there
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old3 = '''            mapping.column = column
            mapping.header = header'''
assert old3 in t, 'window anchor'
new3 = '''            mapping.column = column
            mapping.header = header
        from ..units import parse_declared_unit
        mapping.unit = parse_declared_unit(header) or ""'''
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('declared units recorded on mappings')
