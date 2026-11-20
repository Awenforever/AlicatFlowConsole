
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\device_dialog.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 3. stash the form before switching chips
sub('''    def _select_device(self, device_id: str, initial: bool = False) -> None:
        device = next((d for d in self.devices if d.id == device_id), None)
        if device is None:
            return
        self.device = copy.deepcopy(device)''',
    '''    def _read_form(self, device: DeviceConfig) -> tuple[DeviceConfig, MappingConfig]:
        """This page's values as config objects; the widget state stays put."""
        unit_id = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
        dev = copy.deepcopy(device)
        dev.label = self.label_edit.text().strip() or dev.label
        dev.gas = self.gas_combo.currentText().strip()
        dev.role = str(self.role_combo.currentData() or "unknown")
        dev.unit = self.unit_combo.currentText().strip() or dev.unit
        dev.port_id = str(self.port_combo.currentData() or dev.port_id)
        if unit_id and unit_id.isalpha():
            dev.unit_id = unit_id
        dev.full_scale = float(self.full_scale.value())
        dev.max_setpoint = float(self.max_setpoint.value())
        dev.pipe_diameter_mm = float(self.pipe_diameter.value())
        dev.gas_check = self.gas_check.isChecked()
        column = str(self.source_combo.currentData() or "")
        mapping = copy.deepcopy(self.mapping) if self.mapping else MappingConfig(
            device_id=dev.id, column=column)
        mapping.device_id = dev.id
        mapping.column = column
        mapping.header = dict(self.available_columns).get(column, mapping.header or column)
        mapping.scale = float(self.scale.value())
        mapping.offset = float(self.offset.value())
        mapping.blank = str(self.blank_combo.currentData() or "error")
        return dev, mapping

    def _stash_current(self) -> None:
        """Keep this page's edits so a chip switch does not throw them away."""
        if self.device is None:
            return
        try:
            dev, mapping = self._read_form(self.device)
        except Exception:
            return
        self._drafts[dev.id] = dev
        self._draft_mappings[dev.id] = mapping
        if dev.id not in self._dirty:
            self._dirty.append(dev.id)

    def apply_current(self) -> None:
        """Write this page into its draft without closing the dialog."""
        self._stash_current()
        self.feedback.setStyleSheet("color:#027A48;")
        self.feedback.setText(
            f"{self.device.label}: 已应用草稿（切换设备不会丢失；点保存写入配置）。")

    def _select_device(self, device_id: str, initial: bool = False) -> None:
        device = next((d for d in self.devices if d.id == device_id), None)
        if device is None:
            return
        if not initial and self.device is not None:
            self._stash_current()
        device = self._drafts.get(device.id, device)
        self.device = copy.deepcopy(device)''')
p.write_text(t, encoding='utf-8')
print('stash and apply installed')
