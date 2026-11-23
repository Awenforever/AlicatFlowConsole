from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
frag = (ROOT / 'runtime' / 'modbus_write_fn.py').read_text(encoding='utf-8')
bench = ROOT / 'alicat_console' / 'bench_check.py'
text = bench.read_text(encoding='utf-8')
if 'def modbus_setpoint_check' not in text:
    bench.write_text(text + frag, encoding='utf-8')
app = ROOT / 'alicat_console' / 'app.py'
a = app.read_text(encoding='utf-8')
if '--modbus-setpoint-check' not in a:
    marker = '    parser.add_argument("--modbus-probe", action="store_true",'
    addition = ('    parser.add_argument("--modbus-setpoint-check", action="store_true",' + chr(10) +
                '                        help="bench: write the current Modbus setpoint back and verify")' + chr(10))
    a = a.replace(marker, addition + marker, 1)
if 'args.modbus_setpoint_check' not in a:
    marker2 = '    if args.modbus_probe:'
    addition2 = ('    if args.modbus_setpoint_check:' + chr(10) +
                 '        from .bench_check import modbus_setpoint_check' + chr(10) +
                 '        return modbus_setpoint_check(args.config, args.output)' + chr(10))
    a = a.replace(marker2, addition2 + marker2, 1)
app.write_text(a, encoding='utf-8')
print('modbus write check integrated')
