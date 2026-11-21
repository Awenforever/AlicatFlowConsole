
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'daemon.py'
t = p.read_text(encoding='utf-8')

t = t.replace('''    parser.add_argument("--read-only", action="store_true")''',
'''    parser.add_argument("--read-only", action="store_true")
    parser.add_argument("--poll-ms", type=int, default=200,
                        help="poll interval in milliseconds")''')
t = t.replace('''    daemon = IoDaemon(cfg, bus, port=args.port, read_only=args.read_only)''',
'''    daemon = IoDaemon(cfg, bus, port=args.port, read_only=args.read_only,
                      poll_interval_s=max(0.02, args.poll_ms / 1000.0))''')
p.write_text(t, encoding='utf-8')
print('daemon poll interval is configurable')
