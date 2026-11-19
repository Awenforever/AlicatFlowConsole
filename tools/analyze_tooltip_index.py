import json
from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime')
items = json.loads((root / 'tooltip-index.json').read_text(encoding='utf-8'))
print('captured', len(items))
missing = [i for i in items if not i.get('popup_visible')]
print('hidden popup:', len(missing))
for item in missing:
    print('  ', item['index'], item['window'], item['widget'], repr(item['text'][:40]))
mismatch = [i for i in items if i.get('popup_visible') and i.get('popup_text') != i.get('text')]
print('text mismatch:', len(mismatch))
for item in mismatch[:6]:
    print('  ', item['index'], repr(item['text'][:30]), '->', repr(item['popup_text'][:30]))