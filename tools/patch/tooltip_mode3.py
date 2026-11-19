from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = chr(10).join([
    '                           "popup_visible": popup_visible,',
    '                           "popup_text": popup_text})',
])
assert old in t, 'report anchor'
new = chr(10).join([
    '                           "popup_visible": popup_visible,',
    '                           "popup_text": popup_text})',
    '            # Written after every capture: the run is long and a hang',
    '            # must not cost the evidence gathered so far.',
    '            (target_dir / "index.json").write_text(',
    '                json.dumps(report, ensure_ascii=False, indent=2),',
    '                encoding="utf-8")',
])
t = t.replace(old, new, 1)
a.write_text(t, encoding='utf-8')
print('index written per capture')