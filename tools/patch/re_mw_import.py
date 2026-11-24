
from pathlib import Path
p = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console") / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = "from ..protocol import gas_matches, normalize_gas, round_to_decimals"
new = "from ..protocol import (build_register_read, build_register_write,\n                        gas_matches, normalize_gas, round_to_decimals)"
assert old in t
t = t.replace(old, new, 1)
old2 = '        before = transport.transact(f"{device.unit_id}$$R{int(reg)}", retries=0)'
new2 = '        before = transport.transact(build_register_read(device.unit_id, reg), retries=0)'
assert old2 in t
t = t.replace(old2, new2, 1)
p.write_text(t, encoding="utf-8")
print("import and last register fixed")
