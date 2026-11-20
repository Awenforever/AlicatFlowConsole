
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\app.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''def screenshot_mode(config_file, path, delay_ms, demo=False):''',
    '''def screenshot_mode(config_file, path, delay_ms, demo=False, size=None):''')
sub('''    cfg = load_config(config_file)
    window = MainWindow(cfg, demo=demo)
    window.showMaximized()
    state = {"code": 1}''',
    '''    cfg = load_config(config_file)
    window = MainWindow(cfg, demo=demo)
    if size:
        window.showNormal()
        window.resize(*size)
    else:
        window.showMaximized()
    state = {"code": 1}''')
sub('''    parser.add_argument("--screenshot-delay", type=int, default=6000)''',
    '''    parser.add_argument("--screenshot-delay", type=int, default=6000)
    parser.add_argument("--screenshot-size", help="WxH for --screenshot; default maximised")''')
sub('''        return screenshot_mode(args.config, args.screenshot,
                               args.screenshot_delay, demo=args.demo)''',
    '''        size = None
        if args.screenshot_size:
            try:
                width, height = args.screenshot_size.lower().split("x")
                size = (int(width), int(height))
            except ValueError:
                size = None
        return screenshot_mode(args.config, args.screenshot,
                               args.screenshot_delay, demo=args.demo, size=size)''')
p.write_text(t, encoding='utf-8')
print('screenshot mode accepts a window size')
