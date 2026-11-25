from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
frag = (ROOT / 'runtime' / 'hw_residual_fn.py').read_text(encoding='utf-8')
bench = ROOT / 'alicat_console' / 'bench_check.py'
t = bench.read_text(encoding='utf-8')
if 'def residual_check' not in t:
    bench.write_text(t + frag, encoding='utf-8')
app = ROOT / 'alicat_console' / 'app.py'
a = app.read_text(encoding='utf-8')
if '--residual-check' not in a:
    m = '    parser.add_argument("--modbus-hold-check", action="store_true",'
    add1 = ('    parser.add_argument("--residual-check", action="store_true",' + chr(10) +
            '                        help="bench: H1/H2/H4 tare, zero and gas checks")' + chr(10) +
            '    parser.add_argument("--gas-device", default="",' + chr(10) +
            '                        help="device id for the H2 gas-write check")' + chr(10) +
            '    parser.add_argument("--gas-name", default="",' + chr(10) +
            '                        help="gas name written by the H2 check")' + chr(10) +
            '    parser.add_argument("--modbus-tare-check", action="store_true",' + chr(10) +
            '                        help="bench: Modbus tare (command 4 arg 1)")' + chr(10))
    a = a.replace(m, add1 + m, 1)
if 'args.residual_check' not in a:
    m2 = '    if args.modbus_hold_check:'
    add2 = ('    if args.residual_check:' + chr(10) +
            '        from .bench_check import residual_check' + chr(10) +
            '        return residual_check(args.config, args.output, args.gas_device, args.gas_name)' + chr(10) +
            '    if args.modbus_tare_check:' + chr(10) +
            '        from .bench_check import modbus_tare_check' + chr(10) +
            '        return modbus_tare_check(args.config, args.output)' + chr(10))
    a = a.replace(m2, add2 + m2, 1)
app.write_text(a, encoding='utf-8')
print('residual CLI wired')
