# -*- coding: utf-8 -*-
"""Safety fixes derived from independent review (P0 set)."""
from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

proto = ROOT / 'alicat_console' / 'protocol.py'
t = proto.read_text(encoding='utf-8')
old = '''def build_shut(unit_id: str) -> str:
    return build_setpoint(unit_id, 0.0)'''
new = '''def build_shut(unit_id: str, mode: str = "text", full_scale: float | None = None) -> str:
    """Zero setpoint in the device's own dialect.

    Counts firmware (GP07 etc.) rejects the text form "S0.0000"; the
    emergency path must speak the same dialect the poll loop measured.
    """
    if (mode or "text").strip().lower() == "counts":
        if not full_scale or full_scale <= 0:
            raise ProtocolError("满量程未确认，无法发送 counts 归零");
        return build_setpoint_counts(unit_id, 0.0, full_scale)
    return build_setpoint(unit_id, 0.0)'''
assert old in t
t = t.replace(old, new, 1)
proto.write_text(t, encoding='utf-8')

bus = ROOT / 'alicat_console' / 'bus.py'
b = bus.read_text(encoding='utf-8')
b = b.replace('for transport in getattr(self, "_transports", {}).values():', 'for transport in self.transports.values():')
old2 = '''    def shut_device(self, device: DeviceConfig) -> Frame:
        self._check_write()
        t = self._transport(device)
        line = t.transact(build_shut(device.unit_id))'''
new2 = '''    def shut_device(self, device: DeviceConfig) -> Frame:
        self._check_write()
        t = self._transport(device)
        line = t.transact(build_shut(
            device.unit_id, getattr(device, "setpoint_mode", "text"),
            getattr(device, "full_scale", 0.0)))'''
assert old2 in b
b = b.replace(old2, new2, 1)
old3 = '''    def start_stream(self, device: DeviceConfig) -> None:
        """Put one unit into streaming mode (danger tier, always restored)."""
        t = self._transport(device)'''
new3 = '''    def start_stream(self, device: DeviceConfig) -> None:
        """Put one unit into streaming mode (danger tier, always restored)."""
        self._check_write()
        t = self._transport(device)'''
assert old3 in b
b = b.replace(old3, new3, 1)
old4 = '''    def stop_stream(self, device: DeviceConfig) -> None:
        """Restore the unit id after streaming; safe to call twice."""
        t = self._transport(device)'''
new4 = '''    def stop_stream(self, device: DeviceConfig) -> None:
        """Restore the unit id after streaming; safe to call twice."""
        self._check_write()
        t = self._transport(device)'''
assert old4 in b
b = b.replace(old4, new4, 1)
bus.write_text(b, encoding='utf-8')

cp = ROOT / 'alicat_console' / 'control_port.py'
c = cp.read_text(encoding='utf-8')
old5 = '''        command = str(request.get("cmd", "")).strip().lower()'
new5 = '''        command = str(request.get("cmd", "")).strip().lower()
        if command in ("reg_same", "reg_write"):
            engine = getattr(self.window, "engine", None)
            if engine is not None and getattr(engine, "read_only", False):
                return {"ok": False,
                        "error": "只读安全模式：控件口写寄存器被拒绝"}'''
assert old5 in c
c = c.replace(old5, new5, 1)
cp.write_text(c, encoding='utf-8')

mb = ROOT / 'alicat_console' / 'modbus_bus.py'
m = mb.read_text(encoding='utf-8')
old6 = '''    def tare_device(self, device: DeviceConfig) -> str:
        self.command(device, CMD_TARE, 0)
        return "tare ok"'''
new6 = '''    def tare_device(self, device: DeviceConfig) -> str:
        # FlowVision CODA: SpecialCommand(4, 1) starts a tare, (4, 0) aborts.
        self.command(device, CMD_TARE, 1)
        return "tare ok"'''
assert old6 in m
m = m.replace(old6, new6, 1)
mb.write_text(m, encoding='utf-8')
print('safety fixes applied')
