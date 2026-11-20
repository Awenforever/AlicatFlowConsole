
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        if dialog.result_device is None or dialog.result_mapping is None:
            return
        was_connected = bool(self.worker)
        if self.worker:
            self.stop_worker()
        for i, d in enumerate(self.cfg.devices):
            if d.id == device_id:
                self.cfg.devices[i] = dialog.result_device
                break
        # An unassociated mapping is legitimate now (the picker offers
        # "未关联"), so keep the flag in step with the column instead of
        # silently binding the device to an empty column.
        match = dialog.result_mapping
        found = False
        for i, m in enumerate(self.cfg.excel.mappings):
            if m.device_id == device_id:
                self.cfg.excel.mappings[i] = dialog.result_mapping
                found = True
                break
        if not found:
            self.cfg.excel.mappings.append(dialog.result_mapping)'''
assert old in t, 'gear save anchor'
new = '''        if dialog.result_device is None or dialog.result_mapping is None:
            return
        # Every page edited in the dialog is written, not only the last one.
        devices_out = list(getattr(dialog, "result_devices", []) or
                           [dialog.result_device])
        mappings_out = list(getattr(dialog, "result_mappings", []) or
                            [dialog.result_mapping])
        wire_before = self._link_signature(self.cfg)
        for new_device in devices_out:
            for i, d in enumerate(self.cfg.devices):
                if d.id == new_device.id:
                    self.cfg.devices[i] = new_device
                    break
        for new_mapping in mappings_out:
            found = False
            for i, m in enumerate(self.cfg.excel.mappings):
                if m.device_id == new_mapping.device_id:
                    self.cfg.excel.mappings[i] = new_mapping
                    found = True
                    break
            if not found:
                self.cfg.excel.mappings.append(new_mapping)
        wire_after = self._link_signature(self.cfg)
        needs_reconnect = wire_before != wire_after
        was_connected = bool(self.worker)
        if needs_reconnect and self.worker:
            self.stop_worker()'''
t = t.replace(old, new, 1)

old2 = '''        if was_connected or self.cfg.ui_scan_confirmed or self.demo:
            self.connect_clicked()'''
assert old2 in t, 'reconnect tail'
new2 = '''        if needs_reconnect and (was_connected or self.cfg.ui_scan_confirmed
                                or self.demo):
            self.connect_clicked()'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('gear save keeps the session unless the link changed')
