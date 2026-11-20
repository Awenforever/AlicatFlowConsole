
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''    def change_device_gas(self, device_id: str, gas: str) -> None:'''
assert old in t, 'window gas anchor'
new = '''    def change_device_gas(self, device_id: str, gas: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None or not gas or device.gas == gas:
            return
        if self.worker is None or not self.connected:
            self._append_log("WARN", f"{device.label}: 尚未连接，无法写入气体。")
            self.show_toast("尚未连接设备，气体未写入", "warn", 3000)
            return
        result = self.worker.change_gas(device_id, gas)
        ok = bool(result[0]) if isinstance(result, tuple) else bool(result)
        if ok:
            self._persist_config()
            self._rebuild_cards()
            self.show_toast(f"{device.label}: 气体已切换为 {gas}", "info", 3000)
        else:
            message = result[1] if isinstance(result, tuple) else "气体写入失败"
            self.show_toast(message, "warn", 4000)
        return

    def _legacy_change_device_gas(self, device_id: str, gas: str) -> None:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('window gas change wired')
