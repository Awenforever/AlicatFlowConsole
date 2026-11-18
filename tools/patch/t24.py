import json
from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
path = root / 'config.rig.json'
data = json.loads(path.read_text(encoding='utf-8'))
mapping = {'ch4_fuel': 'SN565229', 'he_diluent': 'SN66740', 'air_coflow': 'SN61953'}
for device in data['devices']:
    old = device['id']
    if old in mapping:
        device['id'] = mapping[old]
order = data.get('ui_card_order') or []
data['ui_card_order'] = [mapping.get(item, item) for item in order]
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('device ids:', [d['id'] for d in data['devices']])
print('card order:', data['ui_card_order'])