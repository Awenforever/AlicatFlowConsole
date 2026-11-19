from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = chr(10).join([
    '    cfg = load_config(config_file)',
    '    window = MainWindow(cfg, demo=False)',
    '    window.showMaximized()',
    '    report = {"hovered": None, "popup_visible": False, "native_tips": [],',
])
assert old in t, 'mode anchor'
new = chr(10).join([
    '    cfg = load_config(config_file)',
    '    # Demo data guarantees a reading label to hover; the tooltip path is',
    '    # the same one the real devices use.',
    '    window = MainWindow(cfg, demo=True)',
    '    window.showMaximized()',
    '    report = {"hovered": None, "popup_visible": False, "native_tips": [],',
])
t = t.replace(old, new, 1)
a.write_text(t, encoding='utf-8')
print('probe uses demo data')