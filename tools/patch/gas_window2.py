
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        result = self.worker.change_gas(device_id, gas)
        ok = bool(result[0]) if isinstance(result, tuple) else bool(result)
        if ok:
            self._persist_config()
            self._rebuild_cards()
            self.show_toast(f"{device.label}: 气体已切换为 {gas}", "info", 3000)
        else:
            message = result[1] if isinstance(result, tuple) else "气体写入失败"
            self.show_toast(message, "warn", 4000)
        return'''
assert old in t, 'gas call anchor'
new = '''        self.worker.change_gas(device_id, gas)
        return'''
t = t.replace(old, new, 1)

# result handler
old2 = '''    def _legacy_change_device_gas(self, device_id: str, gas: str) -> None:'''
assert old2 in t, 'legacy anchor'
new2 = '''    def on_gas_finished(self, device_id: str, ok: bool, message: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        label = device.label if device else device_id
        if ok:
            self._persist_config()
            self._rebuild_cards()
            self._append_log("INFO", message)
            self.show_toast(f"{label}: {message}", "info", 3200)
        else:
            self._append_log("WARN", message)
            self.show_toast(f"{label}: {message}", "warn", 4000)

    def _legacy_change_device_gas(self, device_id: str, gas: str) -> None:'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('window handles the gas result')
