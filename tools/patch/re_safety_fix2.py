
# -*- coding: utf-8 -*-
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")

def rep(path, old, new, name):
    p = ROOT / path
    t = p.read_text(encoding="utf-8")
    if old not in t:
        raise SystemExit("missing block: " + name)
    p.write_text(t.replace(old, new, 1), encoding="utf-8")

rep("alicat_console/protocol.py",
    'def build_shut(unit_id: str) -> str:\n    return build_setpoint(unit_id, 0.0)',
    'def build_shut(unit_id: str, mode: str = "text", full_scale: float | None = None) -> str:\n'
    '    """Zero setpoint in the device own dialect.\n\n'
    '    Counts firmware rejects the text form S0.0000; the emergency path must\n'
    '    speak the same dialect the poll loop measured.\n'
    '    """\n'
    '    if (mode or "text").strip().lower() == "counts":\n'
    '        if not full_scale or full_scale <= 0:\n'
    '            raise ProtocolError("满量程未确认，无法发送 counts 归零")\n'
    '        return build_setpoint_counts(unit_id, 0.0, full_scale)\n'
    '    return build_setpoint(unit_id, 0.0)',
    "build_shut")

rep("alicat_console/bus.py",
    'for transport in getattr(self, "_transports", {}).values():',
    'for transport in self.transports.values():',
    "read_only attr")

rep("alicat_console/bus.py",
    '    def shut_device(self, device: DeviceConfig) -> Frame:\n'
    '        self._check_write()\n'
    '        t = self._transport(device)\n'
    '        line = t.transact(build_shut(device.unit_id))',
    '    def shut_device(self, device: DeviceConfig) -> Frame:\n'
    '        self._check_write()\n'
    '        t = self._transport(device)\n'
    '        line = t.transact(build_shut(\n'
    '            device.unit_id, getattr(device, "setpoint_mode", "text"),\n'
    '            getattr(device, "full_scale", 0.0)))',
    "shut_device")

rep("alicat_console/bus.py",
    '    def start_stream(self, device: DeviceConfig) -> None:\n'
    '        """Put one unit into streaming mode (danger tier, always restored)."""\n'
    '        t = self._transport(device)',
    '    def start_stream(self, device: DeviceConfig) -> None:\n'
    '        """Put one unit into streaming mode (danger tier, always restored)."""\n'
    '        self._check_write()\n'
    '        t = self._transport(device)',
    "start_stream")

rep("alicat_console/bus.py",
    '    def stop_stream(self, device: DeviceConfig) -> None:\n'
    '        """Restore the unit id after streaming; safe to call twice."""\n'
    '        t = self._transport(device)',
    '    def stop_stream(self, device: DeviceConfig) -> None:\n'
    '        """Restore the unit id after streaming; safe to call twice."""\n'
    '        self._check_write()\n'
    '        t = self._transport(device)',
    "stop_stream")

rep("alicat_console/control_port.py",
    '        command = str(request.get("cmd", "")).strip().lower()',
    '        command = str(request.get("cmd", "")).strip().lower()\n'
    '        if command in ("reg_same", "reg_write"):\n'
    '            engine = getattr(self.window, "engine", None)\n'
    '            if engine is not None and getattr(engine, "read_only", False):\n'
    '                return {"ok": False,\n'
    '                        "error": "只读安全模式：控件口写寄存器被拒绝"}',
    "control port guard")

rep("alicat_console/modbus_bus.py",
    '    def tare_device(self, device: DeviceConfig) -> str:\n'
    '        self.command(device, CMD_TARE, 0)\n'
    '        return "tare ok"',
    '    def tare_device(self, device: DeviceConfig) -> str:\n'
    '        # FlowVision CODA: SpecialCommand(4, 1) starts a tare, (4, 0) aborts.\n'
    '        self.command(device, CMD_TARE, 1)\n'
    '        return "tare ok"',
    "modbus tare")
print("safety fixes applied")
