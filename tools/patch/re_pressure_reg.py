
# -*- coding: utf-8 -*-
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")

def rep(rel, old, new):
    p = ROOT / rel
    t = p.read_text(encoding="utf-8")
    if old not in t:
        raise SystemExit("missing in " + rel)
    p.write_text(t.replace(old, new, 1), encoding="utf-8")

rep("alicat_console/bus.py",
    '    def read_manufacturer(self, device: DeviceConfig,',
    '    def tare_pressure(self, device: DeviceConfig) -> str:\n'
    '        """Re-zero the pressure sensor: $$P (FlowVision Pressure.Tare).\n\n'
    '        Separate from the flow tare on purpose: a flow-meter transducer and\n'
    '        its pressure sensor drift independently.\n'
    '        """\n'
    '        self._check_write()\n'
    '        return self._transport(device).transact(\n'
    '            build_pressure_tare(device.unit_id))\n'
    '\n'
    '    def read_manufacturer(self, device: DeviceConfig,')

rep("alicat_console/bus.py",
    'from .protocol import (\n    build_setpoint,',
    'from .protocol import (\n    build_pressure_tare, build_setpoint,')

rep("alicat_console/engine.py",
    '        self._tare_at[device.id] = time.monotonic()',
    '        pressure_note = ""\n'
    '        try:\n'
    '            pressure_answer = self.bus.tare_pressure(device)\n'
    '            pressure_note = f"；压力调零应答 {pressure_answer!r}"\n'
    '        except Exception as exc:  # noqa: BLE001 - flow tare already succeeded\n'
    '            pressure_note = f"；压力调零失败 {exc}"\n'
    '        self._tare_at[device.id] = time.monotonic()')

rep("alicat_console/engine.py",
    '                  f"设备应答 {answer!r}")',
    '                  f"设备应答 {answer!r}{pressure_note}")')

rep("alicat_console/ui/main_window.py",
    '            return transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)',
    '            return transport.transact(build_register_read(device.unit_id, reg), retries=0)')
rep("alicat_console/ui/main_window.py",
    '        before = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)',
    '        before = transport.transact(build_register_read(device.unit_id, reg), retries=0)')
rep("alicat_console/ui/main_window.py",
    '        command = f"{device.unit_id}$$W{int(reg)}={match}"',
    '        command = build_register_write(device.unit_id, reg, match)')
rep("alicat_console/ui/main_window.py",
    '        command = f"{device.unit_id}$$W{int(reg)}={int(value)}"',
    '        command = build_register_write(device.unit_id, reg, int(value))')
rep("alicat_console/ui/main_window.py",
    '        after = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)',
    '        after = transport.transact(build_register_read(device.unit_id, reg), retries=0)')
print("wired pressure tare + register builders")
