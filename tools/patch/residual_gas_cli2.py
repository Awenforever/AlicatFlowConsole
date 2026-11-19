from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')

arg_anchor = '    parser.add_argument("--link-check", action="store_true",'
assert arg_anchor in t, 'arg anchor'
arg_line = '    parser.add_argument("--gas-catalogue", action="store_true", help="read the gas catalogue (read-only)")'
t = t.replace(arg_anchor, arg_line + chr(10) + arg_anchor, 1)

disp = '    if args.link_check:' + chr(10) + '        return link_check_mode(args.config, args.output)'
assert disp in t, 'dispatch anchor'
new_disp = disp + chr(10) + '    if args.gas_catalogue:' + chr(10) + '        return gas_catalogue_mode(args.output)'
t = t.replace(disp, new_disp, 1)

func_anchor = 'def link_check_mode('
assert func_anchor in t
func = chr(10).join([
    'def gas_catalogue_mode(output: str | None = None) -> int:',
    '    """Read-only: report which gas table the console would use."""',
    '    import json',
    '',
    '    from .gases import gas_catalogue_source, gas_entries',
    '',
    '    rows = gas_entries()',
    '    payload = {',
    '        "app": "AlicatFlowConsole",',
    '        "mode": "gas-catalogue",',
    '        "source": gas_catalogue_source(),',
    '        "count": len(rows),',
    '        "first": [row["short"] for row in rows[:6]],',
    '        "last": [row["short"] for row in rows[-3:]],',
    '    }',
    '    text = json.dumps(payload, ensure_ascii=False, indent=2)',
    '    if output:',
    '        Path(output).write_text(text, encoding="utf-8")',
    '    print(text)',
    '    return 0',
    '',
    '',
])
t = t.replace(func_anchor, func + func_anchor, 1)
p.write_text(t, encoding='utf-8')
print('gas-catalogue CLI wired')