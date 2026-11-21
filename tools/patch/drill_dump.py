
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'tools' / 'drill' / 'daemon_drill.py'
t = p.read_text(encoding='utf-8')
old = '''        if policy == "zero":
            if not bus.shut or not bus.held:'''
assert old in t
new = '''        note(f"daemon state: rpc={daemon._rpc_client is not None} "
             f"json={daemon._client is not None} busy={daemon._rpc_busy} "
             f"silent={time.monotonic() - daemon._client_seen:.1f}s "
             f"safe={daemon._safe_stopped} events={daemon.events[-3:]}")
        if policy == "zero":
            if not bus.shut or not bus.held:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('drill dumps daemon state')
