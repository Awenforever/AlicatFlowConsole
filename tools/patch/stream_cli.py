
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
t = t.replace('''    if args.link_check_live:''',
'''    if args.stream_probe is not None:
        from .stream_probe import run as run_stream_probe

        return run_stream_probe(args.config, args.stream_probe)

    if args.link_check_live:''')
t = t.replace('''    parser.add_argument("--read-only"''',
'''    parser.add_argument("--stream-probe", nargs="?", const="",
                        default=None, metavar="UNIT",
                        help="try streaming mode on one unit (or all) and restore it")
    parser.add_argument("--read-only"''')
p.write_text(t, encoding='utf-8')
print('stream probe CLI added')
