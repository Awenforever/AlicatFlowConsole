
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# connect the signal where the other worker signals are connected
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        self.worker.units_finished.connect(self.on_units_finished)'''
assert old in t, 'connect anchor'
new = '''        self.worker.units_finished.connect(self.on_units_finished)
        self.worker.gas_finished.connect(self.on_gas_finished)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# control port: gas change (engine enforces the zero-setpoint rule)
p = ROOT / 'alicat_console' / 'control_port.py'
t = p.read_text(encoding='utf-8')
old2 = '''        if command in ("set", "zero"):'''
assert old2 in t, 'dispatch anchor'
new2 = '''        if command == "gas":
            device_id = str(request.get("device", "")).strip()
            gas = str(request.get("gas", "")).strip()
            if not gas:
                return {"ok": False, "error": "gas is required"}
            if self.window.read_only:
                return {"ok": False, "error": "read-only mode refuses writes"}
            self.window.change_device_gas(device_id, gas)
            return {"ok": True, "device": device_id, "gas": gas,
                    "note": "queued; watch the log for the read-back result"}
        if command in ("set", "zero"):'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('gas signal connected and exposed')
