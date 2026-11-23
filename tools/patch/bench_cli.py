from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '    parser.add_argument("--link-check", action="store_true",'
assert old in t
new = ('    parser.add_argument("--setpoint-check", action="store_true",' + chr(10) +
       '                        help="bench: write the current setpoint back, verify, then reconnect")' + chr(10) + old)
t = t.replace(old, new, 1)
old2 = '    if args.probe_hardware:'
assert old2 in t
new2 = ('    if args.setpoint_check:' + chr(10) +
        '        from .bench_check import setpoint_check' + chr(10) +
        '        return setpoint_check(args.config, args.output)' + chr(10) +
        '    if args.probe_hardware:')
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('cli wired')
