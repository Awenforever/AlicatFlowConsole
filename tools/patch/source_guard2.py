
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        if dialog.result_device is None or dialog.result_mapping is None:
            return'''
assert old in t, 'gear anchor'
new = '''        if dialog.result_device is None or dialog.result_mapping is None:
            return
        # A save that moves a source column is a rebinding; it waits for zero.
        old_mapping = self._mappings.get(device_id)
        new_column = dialog.result_mapping.column or ""
        old_column = (old_mapping.column if old_mapping else "") or ""
        if new_column != old_column and self._live_flow_reason():
            self._block_source_change("更换来源列", device_id)
            return'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('gear save also blocked on live flow')
