
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 1. the missing import that made "apply" die silently on a new port
sub('''from ..models import (
    ApplyResult, AppConfig, Condition, ConnectionResult, DeviceConfig,
    DeviceSnapshot, MappingConfig, ShutResult, WorkbookData,
)''',
    '''from ..models import (
    ApplyResult, AppConfig, Condition, ConnectionResult, DeviceConfig,
    DeviceSnapshot, MappingConfig, PortConfig, ShutResult, WorkbookData,
)''')

# 2. unchecked devices are disconnected, not deleted
sub('''            if device not in new_devices:
                new_devices.append(device)''',
    '''            device.enabled = True
            if device not in new_devices:
                new_devices.append(device)

        # Ticking a device means "connect it".  Anything already configured
        # but left unticked is disconnected by disabling it, never deleted:
        # its label, range and Excel mapping stay for the next scan.
        ticked_ids = {device.id for device in new_devices}
        for old_device in old_devices:
            if old_device.id not in ticked_ids:
                old_device.enabled = False
                new_devices.append(old_device)''')

# 3. an exception in this path must reach the operator instead of vanishing
sub('''        if not dialog.exec():
            return
        self._apply_discovered_devices(dialog.selected_devices)''',
    '''        if not dialog.exec():
            return
        try:
            self._apply_discovered_devices(dialog.selected_devices)
        except Exception as exc:  # a Qt slot swallows this otherwise
            self._append_log("ERROR", f"应用扫描结果失败：{exc}")
            self.show_toast(f"应用扫描结果失败：{exc}", "error", 4200)
            raise''')

p.write_text(t, encoding='utf-8')
print('import, semantics and error surface fixed')
