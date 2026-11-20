
import json
from pathlib import Path

root = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
base = json.loads((root / 'config.rig.json').read_text(encoding='utf-8'))

grid = json.loads(json.dumps(base))
grid['ui_view_mode'] = 'grid'
(root / 'runtime' / 'cfg-grid.json').write_text(
    json.dumps(grid, ensure_ascii=False, indent=2), encoding='utf-8')

offline = json.loads(json.dumps(base))
offline['ui_view_mode'] = 'grid'
for port in offline.get('ports', []):
    port['port'] = 'COM90'
(root / 'runtime' / 'cfg-offline.json').write_text(
    json.dumps(offline, ensure_ascii=False, indent=2), encoding='utf-8')
print('configs written')
