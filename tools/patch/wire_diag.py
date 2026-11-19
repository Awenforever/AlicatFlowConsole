from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')

# --- worker: watchdog on every poll ---
w = root / 'alicat_console' / 'worker.py'
t = w.read_text(encoding='utf-8')
if 'from .linkwatch import LinkWatchdog' not in t:
    anchor = 'from .engine import'
    idx = t.index(anchor)
    t = t[:idx] + 'from .linkwatch import LinkWatchdog' + chr(10) + t[idx:]

old_poll = '''        self._poll_count = getattr(self, "_poll_count", 0) + 1
        for snap in snaps:
            self.session.measurement(self._current_condition, snap)
        self.snapshots_changed.emit(snaps)'''
assert old_poll in t, 'poll anchor'
new_poll = '''        self._poll_count = getattr(self, "_poll_count", 0) + 1
        for snap in snaps:
            self.session.measurement(self._current_condition, snap)
        # One line when a unit goes silent and one when it answers again: a
        # flaky unit otherwise leaves no trace beyond a grey card.
        for level, message in self._watchdog.observe(snaps):
            self.log.emit(level, message)
        self.snapshots_changed.emit(snaps)'''
t = t.replace(old_poll, new_poll, 1)

init_anchor = '        self._last_poll = 0.0'
assert init_anchor in t, 'init anchor'
t = t.replace(init_anchor,
              init_anchor + chr(10) + '        self._watchdog = LinkWatchdog(threshold_s=3.0)', 1)
w.write_text(t, encoding='utf-8')

# --- app: --port-report ---
a = root / 'alicat_console' / 'app.py'
ta = a.read_text(encoding='utf-8')
lines = ta.split(chr(10))
arg_idx = next(i for i, s in enumerate(lines) if '--link-check-live' in s and 'add_argument' in s)
lines.insert(arg_idx, '    parser.add_argument("--port-report", action="store_true", help="检查每个配置串口是否存在、是否被占用")')
lines.insert(arg_idx + 1, '    parser.add_argument("--port-report-json", action="store_true", help="与 --port-report 一起用，输出 JSON")')

disp = next(i for i, s in enumerate(lines) if 'if args.link_check_live:' in s)
lines.insert(disp, '    if args.port_report:')
lines.insert(disp + 1, '        return port_report_mode(args.config, as_json=args.port_report_json)')
lines.insert(disp + 2, '')

helper_idx = next(i for i, s in enumerate(lines) if s.startswith('def link_check_live('))
helper = '''def port_report_mode(config_file, as_json: bool = False) -> int:
    """Answer "is the port there, is it held, is it the right device"."""
    import json as _json

    from .portinfo import render, report

    cfg = load_config(config_file)
    payload = report(cfg.ports)
    if as_json:
        print(_json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render(payload))
    return 0


'''
lines[helper_idx:helper_idx] = helper.split(chr(10))
a.write_text(chr(10).join(lines), encoding='utf-8')
print('watchdog wired and --port-report added')