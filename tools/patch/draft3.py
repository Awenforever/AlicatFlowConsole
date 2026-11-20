
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\device_dialog.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# mapping draft when a chip is revisited
sub('''        self.mapping = next(
            (copy.deepcopy(m) for m in self.cfg.excel.mappings
             if m.device_id == device.id),
            None,
        )''',
    '''        self.mapping = self._draft_mappings.get(device.id) or next(
            (copy.deepcopy(m) for m in self.cfg.excel.mappings
             if m.device_id == device.id),
            None,
        )''')

# accept: keep every edited page, not just the visible one
sub('''        self.result_device = dev
        self.result_mapping = mapping
        self.mapping = mapping
        super().accept()''',
    '''        self._drafts[dev.id] = dev
        self._draft_mappings[dev.id] = mapping
        if dev.id not in self._dirty:
            self._dirty.append(dev.id)
        devices_out: list[DeviceConfig] = []
        mappings_out: list[MappingConfig] = []
        for device_id in self._dirty:
            draft = self._drafts.get(device_id)
            draft_mapping = self._draft_mappings.get(device_id)
            if draft is None or draft_mapping is None:
                continue
            devices_out.append(draft)
            mappings_out.append(draft_mapping)
        self.result_devices = devices_out
        self.result_mappings = mappings_out
        self.result_device = dev
        self.result_mapping = mapping
        self.mapping = mapping
        super().accept()''')
p.write_text(t, encoding='utf-8')
print('accept returns every edited page')
