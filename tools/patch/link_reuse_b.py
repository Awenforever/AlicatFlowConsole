from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'linkcheck.py'
t = p.read_text(encoding='utf-8')

# accept live transports and reuse them
old = 'def check_link(port_cfgs, units: list[str], listen_s: float = 2.0,' + chr(10) + '               timeout_ms: int = 800) -> list[PortReport]:'
assert old in t, 'signature anchor'
new = chr(10).join([
    'def check_link(port_cfgs, units: list[str], listen_s: float = 2.0,',
    '               timeout_ms: int = 800, live=None) -> list[PortReport]:',
    '    """Open each port, listen, then poll the given units.',
    '',
    '    ``live`` maps port id to an already-open transport.  The diagnostics',
    '    window runs inside the process that owns the ports, so opening them',
    '    again would only produce "拒绝访问"; those ports are checked through',
    '    the live handle and marked as reused.',
    '    """',
])
t = t.replace(old, new + chr(10) + '    """Open each port, listen, then poll the given units."""', 1)
t = t.replace('    """Open each port, listen, then poll the given units."""' + chr(10) + '    reports: list[PortReport] = []',
              '    reports: list[PortReport] = []', 1)

loop_anchor = '    for cfg in port_cfgs:' + chr(10) + '        report = PortReport(port_id=cfg.id, configured=cfg.port or "")'
assert loop_anchor in t, 'loop anchor'
reuse = chr(10).join([
    '    live = live or {}',
    '    for cfg in port_cfgs:',
    '        report = PortReport(port_id=cfg.id, configured=cfg.port or "")',
    '        transport = live.get(cfg.id)',
    '        if transport is not None and getattr(transport, "is_open", False):',
    '            report.reused = True',
    '            report.opened = True',
    '            report.resolved = getattr(transport, "resolved_port", "") or ""',
    '            report.adapter = adapter_label(report.resolved)',
    '            for unit in units:',
    '                entry = {"unit": unit, "bytes": 0, "hex": "",',
    '                         "ms": None, "error": ""}',
    '                started = time.monotonic()',
    '                try:',
    '                    line = transport.transact(build_poll(unit))',
    '                    entry["ms"] = round((time.monotonic() - started) * 1000.0, 1)',
    '                    entry["bytes"] = len(line) + 1',
    '                    entry["hex"] = _hex((line + chr(13)).encode("ascii", "replace"))',
    '                except Exception as exc:',
    '                    entry["error"] = f"{type(exc).__name__}: {exc}"',
    '                report.polls.append(entry)',
    '            reports.append(report)',
    '            continue',
])
t = t.replace(loop_anchor, reuse, 1)
p.write_text(t, encoding='utf-8')
print('reuse path added')