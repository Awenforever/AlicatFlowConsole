
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# one place that answers "is anything flowing or commanded right now?"
sub('''    def unbind_device_source(self, device_id: str) -> None:''',
    '''    def _live_flow_reason(self) -> str:
        """Why a source binding must not change right now, or "" if it may.

        Rebinding a column changes which number feeds a meter.  Doing that
        while any meter is commanded or actually flowing risks sending a
        different target to a live valve, so it waits for everything to be 0.
        """
        for device in self._devices:
            snap = self._last_snapshots.get(device.id)
            if snap is None:
                continue
            setpoint = getattr(snap, "setpoint", None)
            flow = getattr(snap, "mass_flow", None)
            threshold = max(1e-9, 0.005 * float(device.full_scale or 0.0))
            if (setpoint is not None and abs(float(setpoint)) > 1e-9) or \\
                    (flow is not None and abs(float(flow)) > threshold):
                return (f"{device.label}: 设定 {setpoint if setpoint is not None else '—'}"
                        f" / 实测 {flow if flow is not None else '—'} {device.unit}")
        return ""

    def _block_source_change(self, action: str, device_id: str) -> bool:
        reason = self._live_flow_reason()
        if not reason:
            return False
        device = next((d for d in self._devices if d.id == device_id), None)
        label = device.label if device else device_id
        message = f"{label}: 有设备非零，禁止{action}（{reason}）。请先全部归零。"
        self._append_log("WARN", message)
        self.show_toast("有设备非零，请先全部归零再改来源列", "warn", 3200)
        return True

    def unbind_device_source(self, device_id: str) -> None:''')

# guard the two entry points
sub('''        device = next((d for d in self._devices if d.id == device_id), None)
        mapping = self._mappings.get(device_id)
        label = device.label if device else device_id
        if mapping is None or not mapping.column:''',
    '''        if self._block_source_change("解除来源列绑定", device_id):
            return
        device = next((d for d in self._devices if d.id == device_id), None)
        mapping = self._mappings.get(device_id)
        label = device.label if device else device_id
        if mapping is None or not mapping.column:''')

sub('''    def change_device_source(self, device_id: str, column: str, header: str,
                             interactive: bool = True) -> bool:
        device = next((d for d in self._devices if d.id == device_id), None)''',
    '''    def change_device_source(self, device_id: str, column: str, header: str,
                             interactive: bool = True) -> bool:
        if self._live_flow_reason():
            self._block_source_change("更换来源列", device_id)
            return False
        device = next((d for d in self._devices if d.id == device_id), None)''')
p.write_text(t, encoding='utf-8')
print('source rebinding is blocked while anything is non-zero')
