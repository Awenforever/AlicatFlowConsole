import json
from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\hv')
items = json.loads((root / 'index.json').read_text(encoding='utf-8'))
print('captured', len(items))
hidden = [i for i in items if not i['popup_visible']]
print('no popup:', len(hidden))
for i in hidden:
    print('  ', i['index'], i['widget'], repr(i['text'][:34]), 'native=', i['native_tips'])
withtips = [i for i in items if i['native_tips']]
print('native tips seen:', len(withtips))