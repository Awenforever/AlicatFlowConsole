from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
e = root / 'alicat_console' / 'engine.py'
t = e.read_text(encoding='utf-8')

start = t.index('            kpa = mean * 6.894757')
end = t.index('            self._zero_pressure[device_id] = mean', start)
end = t.index(chr(10), end) + 1
t = t[:start] + t[end:]

old_consts = chr(10).join([
    '    # Absolute pressure a vented rig can plausibly sit at: sea level to',
    '    # roughly 1500 m, with weather on top.  A reading outside it means the',
    '    # rig is not at ambient and must not become the gauge reference.',
    '    AMBIENT_MIN_KPA = 80.0',
    '    AMBIENT_MAX_KPA = 110.0',
])
assert old_consts in t, 'const anchor'
t = t.replace(old_consts, '', 1)

e.write_text(t, encoding='utf-8')

# the help sheet promised an ambient reference; the rig is a pressure chamber
h = root / 'alicat_console' / 'ui' / 'help_dialog.py'
ht = h.read_text(encoding='utf-8')
ht = ht.replace('也就是相对当前环境压力的差值', '也就是相对启动时那次读数的差值（台架在变压舱里时，基准就是舱压）')
h.write_text(ht, encoding='utf-8')
print('ambient guard removed, help reworded')