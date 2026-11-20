
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\app.py')
t = p.read_text(encoding='utf-8')
old = '''def screenshot_mode(config_file, path, delay_ms):'''
assert old in t, 'sm anchor'
new = '''def screenshot_mode(config_file, path, delay_ms, demo=False):'''
t = t.replace(old, new, 1)

old2 = '''    cfg = load_config(config_file)
    window = MainWindow(cfg, demo=False)
    window.showMaximized()
    state = {"code": 1}'''
assert old2 in t, 'sm body anchor'
new2 = '''    cfg = load_config(config_file)
    window = MainWindow(cfg, demo=demo)
    window.showMaximized()
    state = {"code": 1}'''
t = t.replace(old2, new2, 1)

old3 = '''        return screenshot_mode(args.config, args.screenshot, args.screenshot_delay)'''
assert old3 in t, 'call anchor'
new3 = '''        return screenshot_mode(args.config, args.screenshot,
                               args.screenshot_delay, demo=args.demo)'''
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('screenshot mode can use simulated devices')
