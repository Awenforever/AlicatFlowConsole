
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\view_state.py')
t = p.read_text(encoding='utf-8')
old = '''        tone = "error" if mismatch or critical or snap.error or flow_state == "alarm" else (
            "warn" if supply_warning is not None or flow_state == "drift" else "ok"
        )
        if mismatch:
            text = "气体不一致"
        elif critical:'''
assert old in t, 'tone anchor'
new = '''        # A gas difference is not an error: it is the normal state before the
        # gas is written, and preflight is what refuses to apply.  It shows as
        # an "info" tone with the note, never as a red alarm.
        tone = "error" if critical or snap.error or flow_state == "alarm" else (
            "warn" if supply_warning is not None or flow_state == "drift" else "ok"
        )
        if mismatch:
            text = "气体待同步"
        elif critical:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('gas difference is neutral')
