from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
start = t.index('def see_tooltip_mode(config_file, path) -> int:')
end = t.index('def screenshot_mode(', start)
t = t[:start] + t[end:]
for line in ('    parser.add_argument("--see-tooltip", help="hover the actual-value label, grab the screen, exit")' + chr(10),
             '    if args.see_tooltip:' + chr(10) + '        return see_tooltip_mode(args.config, args.see_tooltip)' + chr(10)):
    t = t.replace(line, '', 1)
a.write_text(t, encoding='utf-8')
print('diagnostic mode removed')