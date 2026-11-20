
import json
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\config.rig.json')
data = json.loads(p.read_text(encoding='utf-8'))
for device in data.get('devices', []):
    unit = device.get('unit_id', '').upper()
    device['gas_register'] = 46 if unit in ('A', 'E') else 125
p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding='utf-8')
print([(d['unit_id'], d.get('gas_register')) for d in data['devices']])
