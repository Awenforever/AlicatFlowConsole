import json
from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
src = root / 'config.rig.json'
data = json.loads(src.read_text(encoding='utf-8'))
for device in data['devices']:
    device['pipe_diameter_mm'] = 3.18
out = root / 'runtime' / 'config.rig.diameter.json'
out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + chr(10), encoding='utf-8')
print('temp config written with diameters:', [d.get('pipe_diameter_mm') for d in data['devices']])