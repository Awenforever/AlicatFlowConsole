from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
frag = (ROOT / 'runtime' / 'link_watch_fn.py').read_text(encoding='utf-8')
bench = ROOT / 'alicat_console' / 'bench_check.py'
t = bench.read_text(encoding='utf-8')
if 'def link_watch' not in t:
    bench.write_text(t + frag, encoding='utf-8')
app = ROOT / 'alicat_console' / 'app.py'
a = app.read_text(encoding='utf-8')
if '--link-watch' not in a:
    m = '    parser.add_argument("--modbus-tare-check", action="store_true",'
    add1 = ('    parser.add_argument("--link-watch", action="store_true",' + chr(10) +
            '                        help="bench: keep one bus session and log online edges")' + chr(10) +
            '    parser.add_argument("--watch-seconds", type=int, default=180,' + chr(10) +
            '                        help="link-watch duration")' + chr(10))
    a = a.replace(m, add1 + m, 1)
if 'args.link_watch' not in a:
    m2 = '    if args.modbus_tare_check:'
    add2 = ('    if args.link_watch:' + chr(10) +
            '        from .bench_check import link_watch' + chr(10) +
            '        return link_watch(args.config, args.watch_seconds, args.output)' + chr(10))
    a = a.replace(m2, add2 + m2, 1)
app.write_text(a, encoding='utf-8')
print('link-watch wired')
