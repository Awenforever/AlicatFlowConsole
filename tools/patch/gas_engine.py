
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\engine.py')
t = p.read_text(encoding='utf-8')
old = '''    def change_units(self, device_id: str, unit: str) -> tuple[bool, str]:'''
assert old in t, 'engine anchor'
new = '''    def change_gas(self, device_id: str, gas: str) -> tuple[bool, str]:
        """Write the calibrated gas and only then update the configuration.

        Refused while any meter is commanded, exactly like a source rebinding:
        changing the gas changes what the numbers mean, so it waits for zero.
        """
        if self.read_only:
            return False, "只读安全模式：禁止修改气体。"
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None or not device.enabled:
            return False, f"{device_id}: 设备未启用"
        if not self.connected:
            return False, "尚未连接设备。"
        for other in self.cfg.devices:
            if not other.enabled:
                continue
            snap = self.snapshots.get(other.id)
            setpoint = getattr(snap, "setpoint", None) if snap else None
            if setpoint is not None and abs(float(setpoint)) > 1e-9:
                msg = (f"{other.label}: 设定 {setpoint:g} {other.unit} 非零，"
                       "禁止修改气体；请先全部归零。")
                self._log("WARN", msg)
                return False, msg
        try:
            self.bus.set_gas(device, gas)
        except Exception as exc:  # noqa: BLE001 - reported to the operator
            msg = f"{device.label}: 气体写入失败：{exc}"
            self._log("ERROR", msg)
            return False, msg
        device.gas = gas
        msg = f"{device.label}: 气体已写入设备并回读确认 → {gas}"
        self._log("INFO", msg)
        return True, msg

    def change_units(self, device_id: str, unit: str) -> tuple[bool, str]:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('engine gas change added')
