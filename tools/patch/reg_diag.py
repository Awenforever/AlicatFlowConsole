
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. window: read one register / write the same value back
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''    def _run_control_step(self, device_id: str, value: float,'''
assert old in t, 'window anchor'
new = '''    def _device_bus(self):
        worker = self.worker
        engine = getattr(worker, "engine", None) if worker else None
        return getattr(engine, "bus", None)

    def read_device_register(self, device_id: str, reg: int) -> str:
        """Read one Alicat register ($$R).  Read-only, no EEPROM write."""
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        return transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)

    def write_device_register_same(self, device_id: str, reg: int) -> dict:
        """Write a register back with the value it already holds.

        One EEPROM cycle, and the device state cannot change: any mismatch
        between the read and the write target aborts before writing.
        """
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        before = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)
        match = None
        for token in before.replace("=", " ").split():
            if token.lstrip("+-").isdigit():
                match = token
        if match is None:
            raise RuntimeError(f"回读里没有数值：{before!r}")
        command = f"{device.unit_id}$$W{int(reg)}={match}"
        after = transport.transact(command, retries=0)
        return {"register": int(reg), "value": match,
                "command": command, "before": before, "after": after}

    def _run_control_step(self, device_id: str, value: float,'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 2. control port: expose the two new diagnostics
p = ROOT / 'alicat_console' / 'control_port.py'
t = p.read_text(encoding='utf-8')
old2 = '''        if command in ("set", "zero"):'''
assert old2 in t, 'dispatch anchor'
new2 = '''        if command == "reg":
            device_id = str(request.get("device", "")).strip()
            try:
                reg = int(request.get("reg"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "reg must be an integer"}
            if not 1 <= reg <= 999:
                return {"ok": False, "error": "reg out of range"}
            try:
                line = self.window.read_device_register(device_id, reg)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
            return {"ok": True, "device": device_id, "register": reg,
                    "line": line}
        if command == "reg_same":
            device_id = str(request.get("device", "")).strip()
            try:
                reg = int(request.get("reg"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "reg must be an integer"}
            try:
                result = self.window.write_device_register_same(device_id, reg)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
            self.window._append_log(
                "INFO", f"控制口：{device_id} 寄存器 {reg} 同值写回 "
                        f"{result['value']}（命令 {result['command']}）")
            return {"ok": True, **result}
        if command in ("set", "zero"):'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('register diagnostics added')
