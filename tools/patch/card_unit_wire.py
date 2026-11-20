
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        card.set_mapping(self._mappings.get(device_id))'''
assert old in t, 'make_card anchor'
new = '''        card.set_mapping(self._mappings.get(device_id))
        mapping = self._mappings.get(device_id)
        card._declared_unit = (getattr(mapping, "unit", "") or "") if mapping else ""'''
t = t.replace(old, new, 1)

# keep the declared unit in step when a mapping changes
old2 = '''    def set_mapping(self, mapping) -> None:'''
if old2 in t:
    new2 = '''    def set_mapping(self, mapping) -> None:
        declared = (getattr(mapping, "unit", "") or "") if mapping else ""
        if declared != getattr(self, "_declared_unit", ""):
            self._declared_unit = declared
            self.update()'''
    t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('cards receive the declared unit')
