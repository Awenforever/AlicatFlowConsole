import json
from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
src = root / 'runtime' / 'AlicatStandardGases.json'
data = json.loads(src.read_text(encoding='utf-8-sig'))
rows = []
for item in data:
    short = (item.get('NameShort') or '').strip()
    long = (item.get('NameLong') or '').strip()
    if not short:
        continue
    rows.append({'id': item.get('ID'), 'short': short,
                 'long': '' if long in ('', '_') else long})
payload = {
    'source': 'Alicat FlowVision 2 AlicatStandardGases.json (names and ids only)',
    'verified_against_flowvision': True,
    'count': len(rows),
    'gases': rows,
}
out = root / 'alicat_console' / 'data' / 'alicat_gases.json'
out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + chr(10), encoding='utf-8')
print('vendored', len(rows), 'gases, first:', rows[0], 'last:', rows[-1])