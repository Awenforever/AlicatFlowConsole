from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'linkcheck.py'
t = p.read_text(encoding='utf-8')
old = 'def link_check(cfg, output=None) -> dict:'
assert old in t
t = t.replace(old, 'def link_check(cfg, output=None, live=None) -> dict:', 1)
t = t.replace('    reports = check_link(cfg.ports, units or ["A"])',
              '    reports = check_link(cfg.ports, units or ["A"], live=live)', 1)
t = t.replace('                "opened": item.opened,',
              '                "opened": item.opened,' + chr(10) + '                "reused": item.reused,', 1)
p.write_text(t, encoding='utf-8')
print('wrapper accepts live transports')