from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
e = root / 'alicat_console' / 'engine.py'
t = e.read_text(encoding='utf-8')
old = chr(10).join([
    '        The rig is open to the burner side when the console starts, so this is',
    '        the local ambient.  Eight seconds of samples (roughly 40 readings) keep',
    '        the sensor noise out of every gauge value that follows; a single sample',
    '        would bake one random instant into the whole session.  Until the window',
])
assert old in t, 'docstring anchor'
new = chr(10).join([
    '        Whatever the rig sits at when the console starts is the reference: on a',
    '        bench that is room air, in a pressure chamber it is the chamber.  The',
    '        reading is taken as measured - no range check, no adjustment.  Eight',
    '        seconds of samples (roughly 40 readings) keep the sensor noise out of',
    '        every value that follows; a single sample would bake one random',
    '        instant into the whole session.  Until the window',
])
t = t.replace(old, new, 1)
e.write_text(t, encoding='utf-8')
print('docstring updated')