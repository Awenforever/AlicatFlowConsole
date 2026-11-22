
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# schedule warm-up after the window is up
old = '''        QTimer.singleShot(1200, self._announce_recovery)'''
assert old in t
t = t.replace(old, '''        QTimer.singleShot(1200, self._announce_recovery)
        # Build the two heavy dialogs after the window is interactive, so the
        # first open is instant.  They are never shown here.
        QTimer.singleShot(2500, self._prebuild_settings_dialog)
        QTimer.singleShot(4500, self._prebuild_device_dialog)''', 1)

old = '''    def open_device_config(self, device_id: str) -> None:'''
assert old in t
t = t.replace(old, '''    def _prebuild_settings_dialog(self) -> None:
        if getattr(self, "_prebuilt_settings", None) is not None:
            return
        if getattr(self, "_settings_dialog", None) is not None:
            return
        try:
            dialog = SettingsDialog(
                self.cfg, self._available_columns, self,
                stats_provider=self._memory_summary,
                snapshot_for=self._last_snapshots.get,
            )
            dialog.reset_buffers_requested.connect(self._reset_buffers)
            self._prebuilt_settings = dialog
            self._prebuilt_settings_cfg = copy.deepcopy(self.cfg)
        except Exception:
            self._prebuilt_settings = None

    def _prebuild_device_dialog(self) -> None:
        if getattr(self, "_prebuilt_device", None) is not None:
            return
        device = self.cfg.devices[0] if self.cfg.devices else None
        if device is None:
            return
        try:
            self._prebuilt_device = DeviceConfigDialog(
                self.cfg, device, self._mappings.get(device.id),
                self._available_columns,
                self._last_snapshots.get(device.id), self,
                snapshot_for=self._last_snapshots.get,
            )
            self._prebuilt_device_id = device.id
            self._prebuilt_device_cfg = copy.deepcopy(self.cfg)
        except Exception:
            self._prebuilt_device = None

    def open_device_config(self, device_id: str) -> None:''', 1)

old = '''        dialog = DeviceConfigDialog(
            self.cfg, device, self._mappings.get(device_id),
            self._available_columns, self._last_snapshots.get(device_id), self,
            snapshot_for=self._last_snapshots.get,
        )'''
assert old in t
t = t.replace(old, '''        dialog = getattr(self, "_prebuilt_device", None)
        if (dialog is not None
                and getattr(self, "_prebuilt_device_id", None) == device_id
                and getattr(self, "_prebuilt_device_cfg", None) == self.cfg):
            self._prebuilt_device = None
        else:
            dialog = None
            self._prebuilt_device = None
            dialog = DeviceConfigDialog(
                self.cfg, device, self._mappings.get(device_id),
                self._available_columns, self._last_snapshots.get(device_id), self,
                snapshot_for=self._last_snapshots.get,
            )''', 1)

old = '''        dialog = SettingsDialog(self.cfg, self._available_columns, self,
                                stats_provider=self._memory_summary,
                                snapshot_for=self._last_snapshots.get)
        dialog.reset_buffers_requested.connect(self._reset_buffers)'''
assert old in t
t = t.replace(old, '''        dialog = getattr(self, "_prebuilt_settings", None)
        if (dialog is not None
                and getattr(self, "_prebuilt_settings_cfg", None) == self.cfg):
            self._prebuilt_settings = None
        else:
            dialog = None
            self._prebuilt_settings = None
            dialog = SettingsDialog(self.cfg, self._available_columns, self,
                                    stats_provider=self._memory_summary,
                                    snapshot_for=self._last_snapshots.get)
            dialog.reset_buffers_requested.connect(self._reset_buffers)''', 1)
p.write_text(t, encoding='utf-8')
print('dialogs prebuild after start-up')
