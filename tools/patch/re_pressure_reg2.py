
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")
def rep(rel, old, new):
    p = ROOT / rel
    t = p.read_text(encoding="utf-8")
    if old not in t:
        raise SystemExit("missing in " + rel + ": " + old[:60])
    p.write_text(t.replace(old, new, 1), encoding="utf-8")

rep("alicat_console/bus.py", "    build_default_unit,\n", "    build_default_unit,\n    build_pressure_tare,\n")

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

# main_window imports
t = (ROOT / "alicat_console" / "ui" / "main_window.py").read_text(encoding="utf-8")
if "build_register_read" not in t.split("class ")[0]:
    marker = "from ..protocol import ("
    idx = t.find(marker)
    if idx < 0:
        raise SystemExit("no protocol import in main_window")
    end = t.find(")", idx)
    t = t[:end] + "    build_register_read, build_register_write,\n" + t[end:]
    (ROOT / "alicat_console" / "ui" / "main_window.py").write_text(t, encoding="utf-8")
print("remaining wiring done")
