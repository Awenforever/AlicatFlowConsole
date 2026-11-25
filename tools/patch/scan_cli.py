from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
frag = (ROOT / 'runtime' / 'scan_fn.py').read_text(encoding='utf-8')
bench = ROOT / 'alicat_console' / 'bench_check.py'
text = bench.read_text(encoding='utf-8')
if 'def scan_hardware' not in text:
    bench.write_text(text + frag, encoding='utf-8')
app = ROOT / 'alicat_console' / 'app.py'
a = app.read_text(encoding='utf-8')
if '--scan' not in a:
    marker = '    parser.add_argument("--probe-hardware", action="store_true",'
    addition = ('    parser.add_argument("--scan", action="store_true",' + chr(10) +
                '                        help="sweep all present COM ports for Alicat units")' + chr(10))
    a = a.replace(marker, addition + marker, 1)
if 'args.scan' not in a:
    marker2 = '    if args.probe_hardware:'
    addition2 = ('    if args.scan:' + chr(10) +
                 '        from .bench_check import scan_hardware' + chr(10) +
                 '        return scan_hardware(args.config, args.output)' + chr(10))
    a = a.replace(marker2, addition2 + marker2, 1)
app.write_text(a, encoding='utf-8')
print('scan CLI wired')
