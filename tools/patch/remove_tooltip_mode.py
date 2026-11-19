from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
start = t.index('def tooltip_shots_mode(config_file, out_dir, delay_ms=1300) -> int:')
end = t.index('def screenshot_mode(', start)
t = t[:start] + t[end:]
t = t.replace('    parser.add_argument("--tooltip-shots", help="hover every hint, capture, write PNGs")' + chr(10), '', 1)
t = t.replace('    if args.tooltip_shots:' + chr(10) + '        return tooltip_shots_mode(args.config, args.tooltip_shots)' + chr(10), '', 1)
a.write_text(t, encoding='utf-8')
print('experimental mode removed from the product')