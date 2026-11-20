
import json
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\config.rig.json')
data = json.loads(p.read_text(encoding='utf-8'))
for device in data.get('devices', []):
    if device.get('unit_id', '').upper() in ('A', 'E'):
        device['setpoint_mode'] = 'counts'
        device['setpoint_counts'] = 64000.0
    else:
        device.setdefault('setpoint_mode', 'text')
        device.setdefault('setpoint_counts', 64000.0)
p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding='utf-8')
print([(d['unit_id'], d.get('setpoint_mode')) for d in data['devices']])
