from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
lines = a.read_text(encoding='utf-8').split(chr(10))

arg_idx = next(i for i, s in enumerate(lines) if '--screenshot-delay' in s)
lines.insert(arg_idx, '    parser.add_argument("--link-check-live", action="store_true")')

disp_idx = next(i for i, s in enumerate(lines) if 'return screenshot_mode(' in s)
lines.insert(disp_idx + 1, '    if args.link_check_live:')
lines.insert(disp_idx + 2, '        return link_check_live(args.config, args.output)')

func_idx = next(i for i, s in enumerate(lines) if s.startswith('def screenshot_mode('))
func = [
    'def link_check_live(config_file, output=None) -> int:',
    '    """Self test through the transports this process just opened."""',
    '    import json',
    '',
    '    from .bus import AlicatBus',
    '    from .config import load_config',
    '    from .linkcheck import link_check',
    '',
    '    cfg = load_config(config_file)',
    '    bus = AlicatBus(cfg, read_only=True)',
    '    payload = {}',
    '    try:',
    '        bus.connect()',
    '        payload = link_check(cfg, live=bus.transports)',
    '    except Exception as exc:',
    '        payload = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "ports": []}',
    '    finally:',
    '        try:',
    '            bus.disconnect()',
    '        except Exception:',
    '            pass',
    '    text = json.dumps(payload, ensure_ascii=False, indent=2)',
    '    if output:',
    '        Path(output).write_text(text, encoding="utf-8")',
    '    print(text)',
    '    return 0 if payload.get("ok") else 1',
    '',
    '',
]
lines[func_idx:func_idx] = func
a.write_text(chr(10).join(lines), encoding='utf-8')
print('link-check-live added')