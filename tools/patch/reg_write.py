
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''    def _run_control_step(self, device_id: str, value: float,'''
assert old in t, 'window anchor'
new = '''    def read_device_table(self, device_id: str) -> str:
        """The MB-style register table (??D*), read only."""
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        lines = transport.transact_lines(f"{device.unit_id}??D*",
                                        timeout_ms=900, max_lines=40)
        return " | ".join(line.strip() for line in lines)

    def write_device_register(self, device_id: str, reg: int, value: int,
                              expect_current: int) -> dict:
        """Write one register, but only if it still holds expect_current.

        The expected value is the operator's declaration of the device state;
        a mismatch aborts before anything is written, which is what keeps a
        unit or gas change from landing on a surprise.
        """
        bus = self._device_bus()
        if bus is None:
            raise RuntimeError("尚未连接设备")
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            raise RuntimeError(f"没有设备 {device_id}")
        transport = bus._transport(device)
        before = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)
        digits = ""
        for token in before.replace("=", " ").split():
            if token.lstrip("+-").isdigit():
                digits = token
        if not digits:
            raise RuntimeError(f"回读里没有数值：{before!r}")
        current = int(digits.lstrip("+-"))
        if current != int(expect_current):
            raise RuntimeError(
                f"寄存器 {reg} 当前是 {current}，与声明的 {expect_current} 不符，"
                "未写入")
        command = f"{device.unit_id}$$W{int(reg)}={int(value)}"
        reply = transport.transact(command, retries=0)
        after = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)
        return {"register": int(reg), "current": current, "target": int(value),
                "command": command, "reply": reply, "after": after}

    def _run_control_step(self, device_id: str, value: float,'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

p = ROOT / 'alicat_console' / 'control_port.py'
t = p.read_text(encoding='utf-8')
old2 = '''        if command in ("set", "zero"):'''
assert old2 in t, 'dispatch anchor'
new2 = '''        if command == "table":
            device_id = str(request.get("device", "")).strip()
            try:
                return {"ok": True, "table": self.window.read_device_table(device_id)}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
        if command == "reg_write":
            device_id = str(request.get("device", "")).strip()
            try:
                reg = int(request.get("reg"))
                value = int(request.get("value"))
                expect = int(request.get("expect_current"))
            except (TypeError, ValueError):
                return {"ok": False,
                        "error": "reg, value and expect_current must be integers"}
            try:
                result = self.window.write_device_register(
                    device_id, reg, value, expect)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
            self.window._append_log(
                "INFO", f"控制口：{device_id} 寄存器 {reg} "
                        f"{result['current']} → {value}（命令 {result['command']}）")
            return {"ok": True, **result}
        if command in ("set", "zero"):'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('guarded register write and table read added')
