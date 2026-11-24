
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")
p = ROOT / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
pairs = [
 ('        return transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)',
  '        return transport.transact(build_register_read(device.unit_id, reg), retries=0)'),
 ('        before = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)',
  '        before = transport.transact(build_register_read(device.unit_id, reg), retries=0)'),
 ('        command = f"{device.unit_id}$$W{int(reg)}={match}"',
  '        command = build_register_write(device.unit_id, reg, match)'),
 ('        command = f"{device.unit_id}$$W{int(reg)}={int(value)}"',
  '        command = build_register_write(device.unit_id, reg, int(value))'),
 ('        after = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)',
  '        after = transport.transact(build_register_read(device.unit_id, reg), retries=0)'),
]
for old, new in pairs:
    if old not in t:
        print("MISS:", old[:60])
    else:
        t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")

# import insertion
t = p.read_text(encoding="utf-8")
if "build_register_read" not in t.split("from .engine")[0]:
    marker = "from ..protocol import ("
    idx = t.find(marker)
    if idx >= 0:
        end = t.find(")", idx)
        t = t[:end] + "    build_register_read, build_register_write,\n" + t[end:]
        p.write_text(t, encoding="utf-8")
        print("import added")
    else:
        print("NO IMPORT MARKER")
else:
    print("import already present")

# engine pressure note (if not already)
e = ROOT / "alicat_console" / "engine.py"
t2 = e.read_text(encoding="utf-8")
if "pressure_note" not in t2:
    old = "        self._tare_at[device.id] = time.monotonic()"
    new = ('        pressure_note = ""\n'
           '        try:\n'
           '            pressure_answer = self.bus.tare_pressure(device)\n'
           '            pressure_note = f"；压力调零应答 {pressure_answer!r}"\n'
           '        except Exception as exc:  # noqa: BLE001 - flow tare already succeeded\n'
           '            pressure_note = f"；压力调零失败 {exc}"\n'
           '        self._tare_at[device.id] = time.monotonic()')
    assert old in t2
    t2 = t2.replace(old, new, 1)
    t2 = t2.replace('f"设备应答 {answer!r}")', 'f"设备应答 {answer!r}{pressure_note}")', 1)
    e.write_text(t2, encoding="utf-8")
    print("engine pressure note added")
else:
    print("pressure note present")
