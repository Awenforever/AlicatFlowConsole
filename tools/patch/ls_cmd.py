
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''    def read_device_table(self, device_id: str) -> str:'''
assert old in t, 'window anchor'
new = '''    def read_device_units(self, device_id: str) -> str:
        """The LS answer: setpoint, unit code and unit text as the device sees it."""
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        return transport.transact(f"{device.unit_id}LS", retries=0)

    def read_device_table(self, device_id: str) -> str:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

p = ROOT / 'alicat_console' / 'control_port.py'
t = p.read_text(encoding='utf-8')
old2 = '''        if command == "table":'''
assert old2 in t, 'dispatch anchor'
new2 = '''        if command == "ls":
            device_id = str(request.get("device", "")).strip()
            try:
                return {"ok": True, "ls": self.window.read_device_units(device_id)}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
        if command == "table":'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('ls command added')
