from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'linkcheck.py'
t = p.read_text(encoding='utf-8')

old = 'def check_link(port_cfgs, units: list[str], listen_s: float = 2.0,' + chr(10) + '               timeout_ms: int = 800, live=None) -> list[PortReport]:'
assert old in t
new = ('def check_link(port_cfgs, units: list[str], listen_s: float = 2.0,' + chr(10) +
       '               timeout_ms: int = 800, live=None, units_by_port=None) -> list[PortReport]:')
t = t.replace(old, new, 1)

old2 = chr(10).join([
    '            for unit in units:',
    '                entry = {"unit": unit, "bytes": 0, "hex": "",',
    '                         "ms": None, "error": ""}',
])
assert old2 in t, 'reuse loop anchor'
new2 = chr(10).join([
    '            expected = None',
    '            if units_by_port is not None:',
    '                expected = units_by_port.get(cfg.id)',
    '            for unit in units:',
    '                entry = {"unit": unit, "bytes": 0, "hex": "",',
    '                         "ms": None, "error": ""}',
    '                if expected is not None and unit not in expected:',
    '                    # A unit that is not wired to this port cannot answer',
    '                    # here; saying so beats reporting a timeout as a fault.',
    '                    entry["not_on_this_port"] = True',
    '                    report.polls.append(entry)',
    '                    continue',
])
t = t.replace(old2, new2, 1)

old3 = '    reports = check_link(cfg.ports, units or ["A"], live=live)'
assert old3 in t
new3 = chr(10).join([
    '    units_by_port = {}',
    '    for device in cfg.devices:',
    '        if device.enabled and device.port_id and device.unit_id:',
    '            units_by_port.setdefault(device.port_id, set()).add(device.unit_id)',
    '    reports = check_link(cfg.ports, units or ["A"], live=live,',
    '                         units_by_port=units_by_port)',
])
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('units not on a port are marked, not failed')