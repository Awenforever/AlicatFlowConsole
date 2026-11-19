import json
from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\tt2')
items = json.loads((root / 'index.json').read_text(encoding='utf-8'))
print('captured', len(items))
hidden = [i for i in items if not i.get('popup_visible')]
print('hidden', len(hidden))
for item in hidden:
    print(' ', item['index'], item['window'], item['widget'], repr(item['text'][:36]))