from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
e = root / 'alicat_console' / 'engine.py'
t = e.read_text(encoding='utf-8')
old = chr(10).join([
    '                                 or len(window) >= 60):',
    '            spread = max(window) - min(window)',
])
assert old in t, 'freeze anchor'
new = chr(10).join([
    '                                 or len(window) >= 60):',
    '            self._zero_pressure[device_id] = mean',
    '            spread = max(window) - min(window)',
])
t = t.replace(old, new, 1)
e.write_text(t, encoding='utf-8')
print('zero freeze restored')