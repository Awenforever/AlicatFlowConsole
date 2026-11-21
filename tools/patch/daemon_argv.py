
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '''        return daemon_main(["--config", args.config or ""] +
                           (["--read-only"] if args.read_only else []))'''
assert old in t
new = '''        argv: list[str] = []
        if args.config:
            argv.extend(["--config", args.config])
        if args.read_only:
            argv.append("--read-only")
        return daemon_main(argv)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('daemon argv fixed')
