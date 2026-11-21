
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')

anchor = '    if args.stream_probe is not None:'
assert anchor in t
t = t.replace(anchor, '''    if args.daemon:
        from .daemon import IoDaemon, main as daemon_main

        return daemon_main(["--config", args.config or ""] +
                           (["--read-only"] if args.read_only else []))

    if args.stream_probe is not None:''', 1)

t = t.replace('''    parser.add_argument("--stream-probe", nargs="?", const="",''',
'''    parser.add_argument("--daemon", action="store_true",
                        help="run the I/O daemon instead of the window")
    parser.add_argument("--stream-probe", nargs="?", const="",''', 1)
p.write_text(t, encoding='utf-8')
print('packaged exe can run the daemon')
